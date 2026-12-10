"""Verify slow remote history through the same HTTP routes used by the dashboard."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, call, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from engine import api, config, db, hermes_gateway, relay, remote_reasoning
from engine.hermes_gateway_client import GatewayRefusal
from scripts.unified_test_support import isolated_database


def page(rows, token, reset=False):
    return dict(session_id="base", rows=rows, next_cursor=token, reset=reset)


def thought(timestamp):
    return dict(row_kind="message", role="assistant", timestamp=timestamp, reasoning=str(timestamp))


class RemotePollingTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(isolated_database())
        self.enterContext(patch.object(remote_reasoning, "_reads", {}))
        pool = self.enterContext(ThreadPoolExecutor(max_workers=2))
        self.enterContext(patch.object(remote_reasoning, "_workers", pool))
        app = FastAPI()
        app.include_router(api.router_api)
        self.http = self.enterContext(TestClient(app, client=("127.0.0.1", 1234)))
        self.client = MagicMock()
        self.enterContext(patch.object(hermes_gateway, "connection", return_value=(self.client, None, [])))
        with closing(db.get_connection()) as conn:
            relay.register_node(conn, "remote-a", "fixture-key")
            generation = relay.generation_advance(conn, "remote-a")
            relay.mark_online(conn, "remote-a", code_version="", mcp_fingerprint="", generation=generation)
            for start in (100, 200):
                conn.execute("INSERT INTO wake_runs(session,profile,runtime_session_id,started_at,ended_at) "
                             "VALUES('work','remote-a','base',?,?)", (start, start + 50))
            conn.commit()

    def poll(self, start, cursor=0, **bounds):
        return self.http.get("/reasoning", params={"profile": "remote-a", "session": "work",
                             "wake_started_at": start, "after_id": cursor, **bounds})

    def test_history_timeout_settings_reach_each_rpc(self):
        resume = "GROUP_REMOTE_RESUME_TIMEOUT_SECONDS"
        export = "GROUP_REMOTE_EXPORT_TIMEOUT_SECONDS"
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(config, "data_dir", return_value=root))
        self.enterContext(patch.object(config, "_dotenv_cache", {}))
        self.enterContext(patch.dict(os.environ, {resume: "", export: ""}))

        def check(resume_seconds, export_seconds):
            self.client.rpc.reset_mock()
            self.client.rpc.side_effect = [GatewayRefusal("unknown_method", -32601),
                                           {"session_id": "continued"}, {"content": '{"messages":[]}'}]
            result = remote_reasoning._fetch("remote-a", "base", "work", "oldest", 100, remote_reasoning.Snapshot())
            self.assertEqual((result.rows, result.legacy, result.error), ((), True, None))
            self.assertEqual(self.client.rpc.call_args_list, [
                call("session.transcript", session_id="base", order="oldest", limit=500,
                     inline_images=False, timeout=export_seconds),
                call("session.resume", session_id="base", omit_messages=True, timeout=resume_seconds),
                call("session.export", session_id="continued", format="json", timeout=export_seconds),
            ])

        check(20, 20)
        (root / ".env").write_text(f"{resume}=12.5\n{export}=35\n", encoding="utf-8")
        config._dotenv_cache.clear()
        check(12.5, 35)
        os.environ[resume] = "23"
        check(23, 35)
        os.environ[export] = "0"
        check(23, 20)
        os.environ[resume] = "invalid"
        os.environ[export] = "inf"
        check(20, 20)

    def test_blocked_gateway_keeps_local_routes_available_and_shares_windows(self):
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)
        def rpc(method, **params):
            if method == "session.transcript":
                entered.set()
                if not release.wait(8):
                    raise TimeoutError
                return page([thought(110), thought(210)], None, True)
            self.fail(method)
        self.client.rpc.side_effect = rpc
        self.assertEqual(self.poll(100).status_code, 202)
        self.assertTrue(entered.wait(1))
        for start in (100, 200, 100):
            self.assertEqual(self.poll(start).status_code, 202)
        nodes = self.http.get("/relay/nodes")
        self.assertEqual(nodes.json()[0]["member"], "remote-a")
        self.assertFalse(release.is_set())
        self.assertEqual(self.client.rpc.call_count, 1)
        release.set()
        with remote_reasoning._lock:
            future = next(iter(remote_reasoning._reads.values()))
        future.result(2)
        for start, expected in [(100, '110'), (200, '210')]:
            response = self.poll(start)
            self.assertEqual(response.status_code, 200)
            self.assertEqual([row["reasoning"] for row in response.json()["entries"]], [expected])
            self.assertEqual(response.json()["process_ended_at"], start + 50)
        self.assertEqual(self.poll(200, 2).json()["entries"], [])
        self.assertEqual(self.client.rpc.call_count, 1)

    def test_ended_run_gets_snapshot_after_final_flush(self):
        def rpc(method, **params):
            return page(list(messages), None, True)
        messages = []
        self.client.rpc.side_effect = rpc
        self.assertEqual(self.poll(100).status_code, 202)
        with remote_reasoning._lock:
            first = next(iter(remote_reasoning._reads.values()))
        captured = first.result(2).captured
        messages.append(thought(130))
        # Mark completion after the first read, even with a coarse system clock.
        ended = captured + 0.001
        while time.time() < ended:
            time.sleep(0.002)
        with closing(db.get_connection()) as conn, conn:
            conn.execute("UPDATE wake_runs SET ended_at=? WHERE started_at=100", (ended,))
        self.assertEqual(self.poll(100, wake_ended_at=150).status_code, 202)
        with remote_reasoning._lock:
            final = next(iter(remote_reasoning._reads.values()))
        final.result(2)
        response = self.poll(100).json()
        self.assertEqual(response["entries"][0]["reasoning"], "130")
        self.assertEqual(response["process_ended_at"], ended)

    def test_timeout_backs_off_without_advancing_or_finishing(self):
        self.client.rpc.side_effect = TimeoutError
        self.assertEqual(self.poll(100).status_code, 202)
        with remote_reasoning._lock:
            future = next(iter(remote_reasoning._reads.values()))
        future.result(2)
        for _ in range(4):
            response = self.poll(100, 7)
            self.assertEqual(response.status_code, 202)
            self.assertGreater(response.json()["retry_after_ms"], 1000)
            self.assertNotIn("process_ended_at", response.json())
        self.assertEqual(self.client.rpc.call_count, 1)

    def test_permanent_parameter_error_is_not_retried_or_exposed(self):
        self.client.rpc.side_effect = GatewayRefusal('invalid_params', 4001, detail='private-value')
        with self.assertLogs(remote_reasoning.logger, 'WARNING') as log:
            self.assertEqual(self.poll(100).status_code, 202)
            next(iter(remote_reasoning._reads.values())).result(2)
        self.assertNotIn('private-value', str(log.output))
        for _ in range(2):
            response = self.poll(100)
            self.assertEqual(response.status_code, 502)
            self.assertEqual(response.json(), {'detail': 'invalid_params'})
        self.assertEqual(self.client.rpc.call_count, 1)

    def test_running_to_ended_keeps_reply_links_and_window_ids(self):
        with closing(db.get_connection()) as conn, conn:
            conn.execute("UPDATE wake_runs SET ended_at=NULL WHERE started_at=200")
            conn.execute("INSERT INTO messages(id,ts,sender,sender_type,content) "
                         "VALUES (42,'fixture','remote-a','bot','answer')")
            conn.execute("INSERT INTO message_executions(message_id,session,wake_started_at,sent_at) "
                         "VALUES(42,'work',200,212)")
        rows = [thought(199), thought(210), dict(row_kind='message', role='tool', name='group_send',
                timestamp=211, tool_call_id='call', args={'text': 'reply'})]
        self.client.rpc.side_effect = [page(rows, 'a', True), page([], 'a'),
                                       page(rows + [thought(220), thought(250)], None, True)]
        self.assertEqual(self.poll(200).status_code, 202)
        next(iter(remote_reasoning._reads.values())).result(2)
        live = self.poll(200).json()
        self.assertEqual([e['id'] for e in live['entries']], [1, 2])
        self.assertEqual(live['replies'], [{'message_id': 42, 'sent_at': 212}])
        with closing(db.get_connection()) as conn, conn:
            conn.execute("UPDATE wake_runs SET ended_at=250 WHERE started_at=200")
        self.assertEqual(self.poll(200, 2).status_code, 202)
        for future in list(remote_reasoning._reads.values()):
            future.result(2)
        final = self.poll(200, 2).json()
        self.assertEqual([(e['id'], e['reasoning']) for e in final['entries']], [(3, '220')])
        self.assertEqual(final['process_ended_at'], 250)
        self.assertEqual(self.client.rpc.call_args.kwargs['order'], 'latest')
        self.assertNotIn('cursor', self.client.rpc.call_args.kwargs)

    def test_after_response_expiry_keep_cursor_until_generation_changes(self):
        self.client.rpc.side_effect = [page([thought(201)], 'a', True), page([], 'a'),
                                       page([], 'a'), page([thought(201)], 'b', True), page([], 'b')]
        def poll(generation):
            return remote_reasoning.read('remote-a', generation, 'base', 'work', 1, 200, None, None)
        with patch.object(remote_reasoning, '_SUCCESS_TTL', 0):
            self.assertIn('retry_after_ms', poll(1))
            next(iter(remote_reasoning._reads.values())).result(2)
        self.assertIn('retry_after_ms', poll(1))
        next(iter(remote_reasoning._reads.values())).result(2)
        self.assertEqual(poll(1), {'entries': [], 'latest_id': 1})
        self.assertIn('retry_after_ms', poll(2))
        for future in list(remote_reasoning._reads.values()):
            future.result(2)
        self.assertEqual([c.kwargs.get('cursor') for c in self.client.rpc.call_args_list],
                         [None, 'a', 'a', None, 'b'])


class TranscriptTests(unittest.TestCase):
    def setUp(self):
        self.client = MagicMock()
        self.enterContext(patch.object(hermes_gateway, 'connection', return_value=(self.client, None, [])))

    def fetch(self, replies, previous=remote_reasoning.Snapshot(), order='oldest', start=100):
        self.client.rpc.reset_mock()
        self.client.rpc.side_effect = replies
        return remote_reasoning._fetch('member', 'base', 'work', order, start, previous)

    def cursors(self):
        return [c.kwargs.get('cursor') for c in self.client.rpc.call_args_list]

    def test_forward_poll_survives_empty_page_and_reuses_across_runs(self):
        first = self.fetch([page([thought(70), thought(101)], 'a', True),
                            page([thought(102)], 'b'), page([], 'b')])
        self.assertEqual(self.cursors(), [None, 'a', 'b'])
        self.assertEqual(len(first.rows), 2)
        empty = self.fetch([page([], 'b')], first)
        self.assertEqual(self.cursors(), ['b'])
        self.assertEqual(empty.rows, first.rows)
        self.assertEqual(remote_reasoning._entries(empty, 2, 100, None)['entries'], [])
        more = self.fetch([page([thought(205)], 'c'), page([], 'c')], empty, start=200)
        self.assertEqual(self.cursors(), ['b', 'c'])
        self.assertEqual([e['reasoning'] for e in more.rows], ['205'])
        self.assertEqual(more.cursor, 'c')

    def test_latest_pages_are_assembled_in_display_order_and_stop_at_window(self):
        snap = self.fetch([page([thought(140), thought(160)], 'older', True),
                           page([thought(95), thought(115)], 'very-old')], order='latest')
        self.assertEqual(self.cursors(), [None, 'older'])
        self.assertIsNone(snap.cursor)
        rows = remote_reasoning._entries(snap, 0, 100, 150)['entries']
        self.assertEqual([r['reasoning'] for r in rows], ['115', '140'])

    def test_reset_consumes_replacement_once_and_skips_compaction(self):
        first = self.fetch([page([thought(110)], 'a', True), page([], 'a')])
        rows = [dict(thought(111), row_kind='compaction'), dict(thought(112), truncated=True, reasoning=''),
                thought(120), dict(row_kind='message', role='tool', timestamp=121, name='group_send',
                args={'text': 'x' * 300}, content='{"message_id":13}')]
        snap = self.fetch([page(rows, 'b', True), page([], 'b')], first)
        self.assertEqual(self.cursors(), ['a', 'b'])
        self.assertEqual([e['reasoning'] for e in snap.rows], ['120', ''])
        self.assertIsNone(snap.rows[1]['reply_message_id'])
        self.assertEqual(len(snap.rows[1]['tool_calls'][0]['args_preview']), 120)

    def test_cursor_refusal_once_and_failed_rebuild_retains_snapshot(self):
        old = self.fetch([page([thought(110)], 'bad', True), page([], 'bad')])
        error = GatewayRefusal('invalid_params', 4001, field='cursor')
        snap = self.fetch([error, page([thought(130)], 'b', True), page([], 'b')], old)
        self.assertEqual(self.cursors(), ['bad', None, 'b'])
        self.assertEqual([r['reasoning'] for r in snap.rows], ['130'])
        for failure in (TimeoutError(), error):
            failed = self.fetch([error, failure], old)
            self.assertEqual(self.cursors(), ['bad', None])
            self.assertEqual(failed.error, 'retry')
            self.assertEqual(failed.rows, old.rows)
            self.assertIsNone(failed.cursor)

    def test_invalid_params_and_business_refusals_never_downgrade(self):
        old = self.fetch([page([], 'a', True)])
        for reason, field in [('permission_denied', 'cursor'), ('session_busy', None),
                              ('not_found', None), ('invalid_params', None), ('invalid_params', 'limit')]:
            snap = self.fetch([GatewayRefusal(reason, 4001, field=field)], old)
            self.assertEqual(self.cursors(), ['a'])
            self.assertEqual(snap.error, 'invalid_params' if reason == 'invalid_params' else 'retry')

    def test_only_missing_method_falls_back_and_keeps_raw_export_ids(self):
        for refusal in [GatewayRefusal('unknown_method'), GatewayRefusal('request_failed', -32601)]:
            raw = dict(id=37, role='assistant', timestamp=101, reasoning='old server')
            legacy = [{'session_id': 'tip'}, {'content': json.dumps({'messages': [raw]})}]
            snap = self.fetch([refusal, *legacy])
            self.assertEqual(remote_reasoning._entries(snap, 0, 100, None)['latest_id'], 37)
            self.fetch(legacy, snap)
            self.assertEqual([c.args[0] for c in self.client.rpc.call_args_list], ['session.resume', 'session.export'])

    def test_failed_or_stalled_page_does_not_commit_partial_progress(self):
        old = self.fetch([page([], 'a', True)])
        for reply in (TimeoutError(), page([thought(130)], 'b'), page([], None)):
            snap = self.fetch([page([thought(110)], 'b'), reply], old)
            self.assertEqual((snap.error, snap.cursor, snap.rows), ('retry', 'a', ()))

    def test_gateway_refusal_and_byte_counts_through_websocket(self):
        from scripts.test_hermes_rpc_recovery import wire
        sent = []
        def handler(socket, request):
            error = dict(code=4001, message='invalid_params',
                         data=dict(reason='invalid_params', field='cursor', detail='bad\nsecret'))
            raw = json.dumps(dict(jsonrpc='2.0', id=request['id'], error=error))
            sent.append(raw)
            socket.send(raw)
        with wire(handler) as (lease, *_):
            lease.client.history_stats = dict(calls=0, tx=0, rx=0)
            with self.assertRaises(GatewayRefusal) as caught:
                lease.rpc('session.transcript', session_id='fixture')
            exc = caught.exception
            self.assertEqual((exc.reason, exc.code, exc.field, exc.diagnostic_detail),
                             ('invalid_params', 4001, 'cursor', 'bad secret'))
            self.assertFalse(hasattr(exc, 'detail'))
            self.assertNotIn('secret', str(exc))
            self.assertEqual(lease.client.history_stats['rx'], len(sent[0].encode()))
            self.assertGreater(lease.client.history_stats['tx'], 0)
            self.assertEqual(lease.client.history_stats['calls'], 1)
