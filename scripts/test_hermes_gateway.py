"""Gateway ownership across engine recovery, HTTP credentials and stop boundaries."""
import os
import threading
import time
import unittest
from unittest.mock import Mock, call, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from engine import api, auth, db, hermes_gateway as gateway, hermes_gateway_ledger as ledger, wake
from scripts.unified_test_support import isolated_database


class GatewayTests(unittest.TestCase):
    def setUp(self):
        from engine.hermes_gateway_client import resume_connections
        resume_connections()
        self.addCleanup(resume_connections)
        fixture = isolated_database()
        fixture.__enter__()
        self.addCleanup(fixture.__exit__, None, None, None)
        self.conn = db.get_connection()
        self.addCleanup(self.conn.close)
        self.session = wake.session_name('default', 'work', None, 'alpha')
        self.start = time.time() - 10
        self.conn.execute('INSERT INTO wake_runs(session,started_at,project,profile,runtime_session_id) '
                          "VALUES(?,?,'alpha','default','sid')", (self.session, self.start))
        self.row = ledger.prepare(self.conn, session=self.session, project='alpha', profile='default', kind='work',
            thread_id=None, task_id=None, job_id=None, event_floor=0, source='', python='["hermes"]',
            home='/isolated', workdir='/isolated/work', session_id='sid', profile_id='home', started_at=self.start)
        self.eid = self.row['execution_id']
        app = FastAPI()
        app.include_router(api.router_api)
        # req#171：来源绑定第二层按 socket peer 核对；夹具用回环模拟生产本机来源
        self.client = TestClient(app, client=('127.0.0.1', 4321))
        self.addCleanup(self.client.close)
        context = dict(profile='default', project='alpha', thread_id=None,
                       session=self.session, wake_started_at=self.start)
        self.headers = {'X-Group-Profile': 'default', 'X-Group-Key': auth.execution_token('default', context)}

    def terminal(self):
        return ledger.apply_receipt(self.conn, self.eid, dict(admission_id='a',
            ref={'session_id': 'sid', 'profile_id': 'home'}, authority_epoch=1,
            execution_generation=1, status='terminal', outcome='completed'))

    def test_recovery_preserves_remote_execution_and_local_credential(self):
        job = self.conn.execute("INSERT INTO wake_jobs(profile,project,kind,trigger,status,enqueued_at) "
                                "VALUES('default','alpha','work','test','running',?)", (db.now_iso(),)).lastrowid
        self.conn.execute('UPDATE hermes_executions SET job_id=? WHERE execution_id=?', (job, self.eid))
        self.conn.commit()
        db.recover_on_startup(self.conn)
        self.assertEqual(self.conn.execute('SELECT status FROM wake_jobs WHERE id=?', (job,)).fetchone()[0], 'done')
        self.assertIsNone(self.conn.execute('SELECT ended_at FROM wake_runs WHERE session=?', (self.session,)).fetchone()[0])
        with patch.object(gateway, '_start_worker') as worker, patch.object(gateway, '_publish'):
            gateway.recover()
        worker.assert_called_once_with(self.eid)
        self.assertIsNone(gateway.process_state(self.session))

    def test_terminal_revokes_token_before_transport_cleanup(self):
        self.assertEqual(self.client.get('/commands', headers=self.headers).status_code, 200)
        self.terminal()
        self.assertFalse(gateway.active(self.session))
        self.assertEqual(len(ledger.cleanup_pending(self.conn, self.session)), 1)
        self.assertEqual(self.client.get('/commands', headers=self.headers).status_code, 401)
        ledger.finish_cleanup(self.conn, self.eid)
        self.assertEqual(gateway.process_state(self.session), [])

    def test_engine_ready_while_gateway_connection_is_blocked(self):
        import asyncio
        from engine import main
        entered, release = threading.Event(), threading.Event()
        remote = Mock()
        def connect(*args, **kwargs):
            entered.set()
            if not release.wait(5):
                raise TimeoutError('isolated gateway unavailable')
            return remote, '/isolated', ['hermes']
        async def check():
            started = time.monotonic()
            async with main._engine_lifespan(FastAPI()):
                self.assertLess(time.monotonic() - started, 2)
                self.assertTrue(entered.wait(1))
                self.assertFalse(release.is_set())
                self.terminal()
                release.set()
                deadline = time.monotonic() + 2
                while self.eid in gateway._workers and time.monotonic() < deadline:
                    await asyncio.sleep(.01)
                self.assertNotIn(self.eid, gateway._workers)
        with patch.object(gateway, 'connection', side_effect=connect), \
             patch.object(gateway, '_publish'), patch.object(gateway, '_finish', return_value=True), \
             patch.object(gateway.sessions, 'attach'), \
             patch('engine.signing_keys.initialize'), patch('engine.events.set_loop'), \
             patch.object(main.queue, 'run_forever', side_effect=lambda stop: stop.wait(5)), \
             patch.object(main.scanner, 'run_forever', side_effect=lambda stop: stop.wait(5)), \
             patch.object(wake, 'active_runs', return_value=[]):
            try:
                asyncio.run(check())
            finally:
                release.set()
                wake._shutting_down.clear()

    def test_inbox_scope_rejects_other_project_and_wrong_kind(self):
        for params in ({'project': 'beta', 'kind': 'work'}, {'project': 'alpha', 'kind': 'chat'},
                       {'project': 'alpha', 'kind': 'work', 'thread_id': '123'}):
            self.assertEqual(self.client.get('/inbox', params=params, headers=self.headers).status_code, 403)
        self.assertEqual(self.client.get('/inbox', params={'profile': 'default', 'project': 'alpha', 'kind': 'work'},
                                         headers=self.headers).status_code, 200)

    def test_heartbeat_tracks_mcp_identity_and_rejects_foreign_topic(self):
        self.assertEqual(self.client.post('/heartbeat', json={'pid': 77, 'thread_id': 2}, headers=self.headers).status_code, 403)
        self.assertEqual(self.client.post('/heartbeat', json={'pid': 77}, headers=self.headers).status_code, 200)
        self.assertEqual(self.conn.execute('SELECT pid FROM wake_runs WHERE session=?', (self.session,)).fetchone()[0], 77)

    def test_unknown_cancel_retains_occupancy_and_never_kills_gateway(self):
        from engine import stop
        with patch.object(gateway, '_start_worker'), patch.object(gateway.time, 'monotonic', side_effect=[0, 31]), \
                patch.object(stop, '_kill_process_tree') as kill, patch.object(stop, '_release_tasks') as release:
            result = stop._stop_session('default', 'alpha', None)
        self.assertFalse(result['stopped'])
        self.assertTrue(gateway.active(self.session))
        self.assertEqual(ledger.read(self.conn, self.eid)['cancel_reason'], 'user')
        kill.assert_not_called()
        release.assert_not_called()

    def test_submit_failure_after_send_remains_unknown_without_resubmission(self):
        ledger.uncertain(self.conn, self.eid, 'transport')
        remote = Mock()
        ledger.reconcile(remote, self.conn, self.eid, now=self.start + 151)
        self.assertEqual(ledger.read(self.conn, self.eid)['state'], 'manual')
        remote.rpc.assert_not_called()

    def test_gateway_restart_and_sqlite_writer_lock_recover_original_receipt(self):
        receipt = dict(admission_id='a', ref={'session_id': 'sid', 'profile_id': 'home'},
                       authority_epoch=1, execution_generation=1, status='started')
        ledger.apply_receipt(self.conn, self.eid, receipt)
        self.conn.execute('BEGIN IMMEDIATE')
        self.addCleanup(self.conn.rollback)
        open_connection = db.get_connection

        def short_timeout():
            conn = open_connection()
            conn.execute('PRAGMA busy_timeout=0')
            return conn

        def release_writer(seconds):
            self.assertGreater(seconds, 0)
            self.conn.rollback()

        remote = Mock()
        states = []
        def get_receipt(method, **params):
            self.assertEqual(method, 'prompt.receipt')
            self.assertEqual((params['session_id'], params['admission_id']), ('sid', 'a'))
            row = ledger.read(self.conn, self.eid)
            states.append((row['state'], row['ended_at']))
            if len(states) == 1:
                return dict(receipt, status='unknown')
            return dict(receipt, status='terminal', outcome='completed')

        remote.rpc.side_effect = get_receipt
        with patch.object(db, 'get_connection', side_effect=short_timeout), \
             patch.object(gateway, 'connection', side_effect=[TimeoutError(), (remote, '/isolated', [])]), \
             patch.object(gateway.sessions, 'attach'), patch.object(gateway.time, 'sleep', side_effect=release_writer), \
             patch('engine.hermes_approvals.sync'), patch('engine.hermes_gateway_steer.observe_session'), \
             patch.object(wake, '_handle_task_exit'):
            gateway._watch(self.eid)
        self.assertEqual(states, [('unknown', None), ('unknown', None)])
        row = ledger.read(self.conn, self.eid)
        self.assertEqual((row['outcome'], row['cleanup_pending']), ('completed', 0))
        self.assertIsNotNone(row['ended_at'])

    def test_cancel_timeout_during_connection_failure_updates_thinking_and_exits(self):
        clock = [time.time()]
        ledger.cancel(self.conn, self.eid, now=clock[0])
        def fail_connection(*args, **kwargs):
            clock[0] += 151
            raise gateway.GatewayTransportError('offline')
        with patch.object(wake, '_running_wakes', {}), patch.object(wake, '_running_sessions', set()), \
             patch.object(wake, '_intentional_stops', set()), \
             patch.object(gateway, 'connection', side_effect=fail_connection) as connect, \
             patch.object(gateway.time, 'time', side_effect=lambda: clock[0]), \
             patch.object(gateway.time, 'sleep') as sleep:
            gateway._publish(ledger.read(self.conn, self.eid))
            gateway._watch(self.eid)
            run = next(r for r in api.get_thinking()['runs'] if r['session'] == self.session)
            self.assertEqual(run['state'], 'manual')
            self.assertEqual(run['cancel_reason'], 'user')
        connect.assert_called_once()
        sleep.assert_not_called()
        self.assertTrue(gateway.active(self.session))
        self.assertIsNone(ledger.read(self.conn, self.eid)['ended_at'])

    def test_expired_cancel_and_recovered_manual_never_open_connection(self):
        ledger.cancel(self.conn, self.eid, now=time.time() - 151)
        with patch.object(gateway, 'connection') as connect, patch.object(gateway.time, 'sleep') as sleep:
            gateway._watch(self.eid)
            gateway._watch(self.eid)
        connect.assert_not_called()
        sleep.assert_not_called()
        self.assertEqual(ledger.read(self.conn, self.eid)['state'], 'manual')

    def test_manual_retry_queries_original_receipt_once_and_keeps_deadlines(self):
        receipt = dict(admission_id='a', ref={'session_id': 'sid', 'profile_id': 'home'},
                       authority_epoch=1, execution_generation=1, status='started')
        ledger.apply_receipt(self.conn, self.eid, receipt)
        before = ledger.cancel(self.conn, self.eid, now=time.time() - 151)
        ledger.uncertain(self.conn, self.eid, 'offline')
        remote = Mock()
        remote.rpc.side_effect = [receipt, {'execution_state': 'idle'}]
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), patch.object(gateway.time, 'sleep') as sleep:
            gateway._watch(self.eid, retry_manual=True)
        self.assertEqual([c.args[0] for c in remote.rpc.call_args_list], ['prompt.receipt', 'session.interrupt'])
        self.assertEqual(remote.rpc.call_args_list[0].kwargs['timeout'], 30)
        sleep.assert_not_called()
        after = ledger.read(self.conn, self.eid)
        self.assertEqual(after['state'], 'manual')
        for key in ('cancel_deadline', 'reconcile_deadline', 'admission_id', 'submission_id'):
            self.assertEqual(after[key], before[key])

    def _assert_cancel_terminal(self, expired, lost=False):
        receipt = dict(admission_id='a', ref={'session_id': 'sid', 'profile_id': 'home'},
                       authority_epoch=1, execution_generation=1, status='started')
        ledger.apply_receipt(self.conn, self.eid, receipt)
        ledger.cancel(self.conn, self.eid, now=time.time() - (151 if expired else 0))
        if expired:
            ledger.uncertain(self.conn, self.eid, 'offline')
        remote = Mock()
        remote.rpc.return_value = dict(receipt, status='terminal', outcome='cancelled')
        if lost:
            remote.rpc.side_effect = [dict(receipt, status='unknown'), remote.rpc.return_value]
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach', return_value={'messages': []}):
            gateway._watch(self.eid, retry_manual=expired)
        self.assertFalse(gateway.active(self.session))
        self.assertEqual(ledger.cleanup_pending(self.conn, self.session), [])
        self.assertIsNotNone(self.conn.execute('SELECT ended_at FROM wake_runs WHERE session=?', (self.session,)).fetchone()[0])
        if lost:
            self.assertEqual([c.args[0] for c in remote.rpc.call_args_list], ['prompt.receipt', 'prompt.resolve_unknown'])

    def test_cancel_success_releases_execution(self):
        self._assert_cancel_terminal(False)

    def test_manual_retry_terminal_releases_execution(self):
        self._assert_cancel_terminal(True)

    def test_manual_retry_resolves_unknown_and_releases_execution(self):
        self._assert_cancel_terminal(True, lost=True)

    def test_cancel_publishes_intent_and_manual_retry_is_explicit(self):
        with patch.object(wake, '_running_wakes', {}), patch.object(wake, '_running_sessions', set()), \
             patch.object(wake, '_intentional_stops', set()), patch.object(gateway, '_start_worker') as worker:
            gateway._publish(self.row)
            gateway.cancel(self.session, timeout=0)
            run = wake.active_runs()[0]
            self.assertEqual((run['state'], run['cancel_reason']), ('cancelling', 'user'))
            worker.assert_called_once_with(self.eid, retry_manual=False)
            ledger.uncertain(self.conn, self.eid, 'offline', now=time.time() + 151)
            gateway.cancel(self.session, timeout=0)
            self.assertEqual(worker.call_args, call(self.eid, retry_manual=True))

    def test_late_status_update_preserves_successor_snapshot(self):
        successor = {'wake_started_at': self.start + 1, 'state': 'running'}
        with patch.object(wake, '_running_wakes', {self.session: successor.copy()}):
            gateway._sync_run_state(ledger.cancel(self.conn, self.eid))
            self.assertEqual(wake._running_wakes[self.session], successor)

    def test_shutdown_skips_gateway_execution_and_releases_locally(self):
        from engine import browser_resources, process_tree
        from engine.lifecycle import Shutdown
        self.addCleanup(wake._shutting_down.clear)
        exited = Mock()
        controller = Shutdown(threading.Event(), exited, timeout=5)
        with patch.object(wake, 'active_runs', return_value=[]), \
             patch.object(browser_resources, 'release', return_value={'ok': True}) as release, \
             patch.object(gateway, 'close_connections') as close_conns, \
             patch.object(gateway, 'cancel') as cancel, \
             patch.object(process_tree, 'terminate') as kill:
            controller.begin()
            try:
                self.assertTrue(wake._shutting_down.wait(2))
                # gateway 托管未终态执行不阻塞引擎退出（设计 4.4：不等 bot 终态）。
                self.assertFalse(controller._busy())
            finally:
                controller.worker.join(7)
            self.assertFalse(controller.worker.is_alive())
            self.assertEqual(controller.snapshot()['state'], 'stopping')
            close_conns.assert_called_once_with(timeout=5)
            release.assert_called_once_with(exclude_managed=True)
            exited.assert_called_once_with()
            cancel.assert_not_called()
            kill.assert_not_called()
            # bot 继续运行：执行仍 active，未被取消。
            self.assertTrue(gateway.active(self.session))

    def test_shutdown_preserves_gateway_execution_through_local_release(self):
        from engine import browser_resources, process_tree
        from engine.lifecycle import Shutdown
        self.addCleanup(wake._shutting_down.clear)
        exited = Mock()
        controller = Shutdown(threading.Event(), exited, timeout=0)
        with patch.object(wake, 'active_runs', return_value=[]), \
             patch.object(gateway, 'close_connections') as close_conns, \
             patch.object(browser_resources, 'release', return_value={'ok': True}) as release, \
             patch.object(process_tree, 'terminate') as kill:
            controller._run()
        self.assertEqual(controller.snapshot()['state'], 'stopping')
        # bot 继续运行：执行仍 active，未被取消、未被本地收尾清除。
        self.assertTrue(gateway.active(self.session))
        close_conns.assert_called_once_with(timeout=5)
        kill.assert_not_called()
        release.assert_called_once_with(exclude_managed=True)
        exited.assert_called_once_with()

    def test_shutdown_does_not_cancel_gateway_execution(self):
        from engine import browser_resources, process_tree
        from engine.lifecycle import Shutdown
        self.addCleanup(wake._shutting_down.clear)
        exited = Mock()
        controller = Shutdown(threading.Event(), exited, timeout=0)
        with patch.object(wake, 'active_runs', return_value=[]), \
             patch.object(gateway, 'close_connections'), \
             patch.object(gateway, 'cancel') as cancel, \
             patch.object(browser_resources, 'release', return_value={'ok': True}) as release, \
             patch.object(process_tree, 'terminate') as kill:
            controller._run()
        self.assertEqual(controller.snapshot()['state'], 'stopping')
        # bot 继续运行：执行仍 active，未取消。
        self.assertTrue(gateway.active(self.session))
        self.assertIsNone(ledger.read(self.conn, self.eid)['cancel_reason'])
        cancel.assert_not_called()
        release.assert_called_once_with(exclude_managed=True)
        exited.assert_called_once_with()
        kill.assert_not_called()

    def test_newer_direct_execution_uses_its_own_process_lifecycle(self):
        self.terminal()
        ledger.finish_cleanup(self.conn, self.eid)
        self.conn.execute('INSERT INTO wake_runs(session,started_at,project,profile) VALUES(?,?,?,?)',
                          (self.session, self.start + 1, 'alpha', 'default'))
        self.conn.commit()
        self.assertIs(gateway.process_state(self.session), False)

    def test_queued_cancellation_preserves_earlier_completed_turn(self):
        ledger.cancel(self.conn, self.eid)
        row = self.terminal()
        remote = Mock()
        with patch.object(gateway.sessions, 'attach', return_value={'messages': [
                {'role': 'user', 'row_id': 5, 'timestamp': self.start - 5}]}), \
                patch.object(gateway.sessions, 'mutate') as mutate:
            gateway._finish(self.conn, row, remote)
        mutate.assert_not_called()
        self.assertFalse(any(c.args and c.args[0] == 'session.mutate' for c in remote.rpc.call_args_list))
        self.assertFalse(gateway.active(self.session))

    def test_pre_submit_failure_finishes_local_execution(self):
        ledger.not_submitted(self.conn, self.eid, 'configuration_failed')
        remote = Mock()
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
                patch.object(gateway.sessions, 'attach'), patch.object(gateway, '_finish', wraps=gateway._finish) as finish, \
                patch.object(wake, '_report_execution_error'), patch.object(wake, '_handle_task_exit'):
            gateway._watch(self.eid)
        self.assertFalse(any(c.args and c.args[0] == 'session.mutate' for c in remote.rpc.call_args_list))
        self.assertFalse(gateway.active(self.session))

    def test_ambiguous_title_does_not_attach_create_or_bind(self):
        remote = Mock()
        remote.rpc.return_value = {'sessions': [{'session_id': 'one'}, {'session_id': 'two'}]}
        with patch.object(gateway.sessions, 'attach') as attach, \
             patch.object(gateway.sessions, 'new') as new:
            with self.assertRaisesRegex(gateway.GatewayRefusal, 'ambiguous_session_title'):
                gateway._binding(self.conn, remote, {'id': 123}, 'alpha', 'default',
                                 'work', None, self.session, '/isolated/work', [])
        attach.assert_not_called()
        new.assert_not_called()
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM session_bindings').fetchone()[0], 0)

    def test_unique_title_becomes_persisted_id_binding(self):
        remote = Mock()
        remote.rpc.return_value = {'sessions': [{'session_id': 'one'}]}
        snapshot = {'session_id': 'one', 'info': {'source': 'acp'}}
        with patch.object(gateway.sessions, 'attach', return_value=snapshot) as attach, \
             patch.object(gateway.sessions, 'new') as new:
            for _ in range(2):
                self.assertEqual(gateway._binding(self.conn, remote, {'id': 123}, 'alpha', 'default',
                                 'work', None, self.session, '/isolated/work', []), snapshot)
        remote.rpc.assert_called_once_with('session.list', title=self.session)
        self.assertEqual(attach.call_args_list, [call(remote, 'one'), call(remote, 'one')])
        new.assert_not_called()
        self.assertEqual(self.conn.execute('SELECT session_id FROM session_bindings').fetchone()[0], 'one')

    def test_remote_binding_omits_history_for_title_and_persisted_id(self):
        client = Mock()
        lease = gateway.RelayLease(client)
        snapshot = {'session_id': 'one', 'info': {'source': 'acp'}, 'messages_omitted': True}
        client.rpc.side_effect = [{'sessions': [{'session_id': 'one'}]}, snapshot, snapshot]
        for _ in range(2):
            self.assertEqual(gateway._binding(self.conn, lease, {'id': 123}, 'alpha', 'default',
                                              'work', None, self.session, '/isolated/work', []), snapshot)
        self.assertEqual(client.rpc.call_args_list, [call('session.list', title=self.session),
                         call('session.resume', session_id='one', omit_messages=True),
                         call('session.resume', session_id='one', omit_messages=True)])

    def test_remote_stop_reads_messages_to_locate_rewind_target(self):
        ledger.cancel(self.conn, self.eid)
        row = self.terminal()
        client = Mock()
        client.rpc.return_value = {'messages': [{'role': 'user', 'row_id': 7, 'timestamp': self.start}],
                                   'session_id': 'sid', 'revision': 4, 'execution_generation': 2}
        with patch.object(gateway.sessions, 'mutate') as mutate:
            gateway._finish(self.conn, row, gateway.RelayLease(client))
        client.rpc.assert_called_once_with('session.resume', session_id='sid')
        self.assertEqual(mutate.call_args.args[2:], ('rewind', {'target_message_id': 7}))

    def test_missing_title_creates_and_binds_native_session(self):
        remote = Mock(endpoint={'profile_id': 'fixture-profile'})
        remote.rpc.return_value = {'sessions': []}
        snapshot = {'session_id': 'new', 'info': {'source': 'acp'}}
        with patch.object(gateway.sessions, 'attach') as attach, \
             patch.object(gateway.sessions, 'new', return_value=snapshot) as new, \
             patch.object(wake, 'wake_system_prompt', return_value='test prompt'):
            self.assertEqual(gateway._binding(self.conn, remote, {'id': 123}, 'alpha', 'default',
                             'work', None, self.session, '/isolated/work', []), snapshot)
        attach.assert_not_called()
        new.assert_called_once()
        self.assertEqual(self.conn.execute('SELECT session_id FROM session_bindings').fetchone()[0], 'new')

    def test_terminal_cleanup_fails_boundedly_and_marks_failed(self):
        self.terminal()
        remote = Mock()
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), \
             patch.object(gateway, '_finish', side_effect=ConnectionError('offline')) as finish, \
             patch.object(gateway.time, 'sleep') as sleep, \
             patch.object(wake, '_handle_task_exit'):
            gateway._watch(self.eid)
        row = ledger.read(self.conn, self.eid)
        self.assertEqual(finish.call_count, 5)
        self.assertEqual(len(sleep.call_args_list), 4)
        for expected, actual in zip((1.0, 2.0, 4.0, 8.0), [c.args[0] for c in sleep.call_args_list]):
            self.assertAlmostEqual(actual, expected, delta=0.5)
        self.assertEqual(row['state'], 'terminal')
        self.assertEqual(row['cleanup_pending'], 1)
        self.assertEqual(row['retry_count'], 5)
        self.assertIn('cleanup_failed after 5 attempts', row['detail'])
        self.assertIsNone(gateway.process_state(self.session))
        self.assertNotIn(self.eid, gateway._workers)
        self.assertEqual(self.client.get('/commands', headers=self.headers).status_code, 401)
        # 耗尽后 recover() 不自动重试（D2：不刷新重试预算、不自动续办）
        with patch.object(gateway, '_publish') as publish, \
             patch.object(gateway, '_start_worker') as worker:
            gateway.recover()
        worker.assert_not_called()
        publish.assert_not_called()
        remote.rpc.assert_not_called()

    def test_cleanup_deadline_expired_marks_failed_without_retry(self):
        self.terminal()
        # 手动把 cleanup_deadline 改为已过期，模拟清理最终期限已到（reviewer #255 次要②）。
        self.conn.execute("UPDATE hermes_executions SET cleanup_deadline=? WHERE execution_id=?",
                          (time.time() - 1, self.eid))
        self.conn.commit()
        remote = Mock()
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), \
             patch.object(gateway, '_finish', side_effect=ConnectionError('offline')) as finish, \
             patch.object(gateway.time, 'sleep'), patch.object(wake, '_handle_task_exit'):
            gateway._watch(self.eid)
        row = ledger.read(self.conn, self.eid)
        self.assertEqual(finish.call_count, 0)
        self.assertEqual(row['retry_count'], 0)
        self.assertIn('cleanup deadline exceeded', row['detail'])
        self.assertEqual(row['cleanup_pending'], 1)

    def test_late_cleanup_does_not_touch_successor_execution(self):
        # D1：A terminal 后清理 worker 迟到，后继 B（同 session 不同 started_at）已登记，
        # A 的收尾按 started_at 精确匹配，不误删 B 的 wake_runs（reviewer #255 次要④）。
        self.terminal()
        b_start = self.start + 5
        self.conn.execute('INSERT INTO wake_runs(session,started_at,project,profile,runtime_session_id) '
                          "VALUES(?,?,'alpha','default','sid-b')", (self.session, b_start))
        self.conn.commit()
        remote = Mock()
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), \
             patch.object(gateway, '_finish', wraps=gateway._finish), \
             patch.object(wake, '_handle_task_exit'):
            gateway._watch(self.eid)
        a_ended = self.conn.execute('SELECT ended_at FROM wake_runs WHERE started_at=?',
                                    (self.start,)).fetchone()[0]
        b_ended = self.conn.execute('SELECT ended_at FROM wake_runs WHERE started_at=?',
                                    (b_start,)).fetchone()[0]
        self.assertIsNotNone(a_ended)  # A 收尾
        self.assertIsNone(b_ended)     # B 未被 A 的迟到清理误删

    def test_recover_resumes_pending_cleanup_within_budget(self):
        self.terminal()
        ledger.register_cleanup_retry(self.conn, self.eid, 'offline', now=time.time() - 10)
        ledger.register_cleanup_retry(self.conn, self.eid, 'offline', now=time.time() - 5)
        remote = Mock()
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), \
             patch.object(gateway, '_finish', wraps=gateway._finish) as finish, \
             patch.object(wake, '_handle_task_exit'), \
             patch.object(gateway, '_start_worker', side_effect=gateway._watch):
            gateway.recover()
        self.assertFalse(any(c.args and c.args[0] == 'session.mutate' for c in remote.rpc.call_args_list))
        self.assertEqual(ledger.read(self.conn, self.eid)['cleanup_pending'], 0)
        self.assertEqual(ledger.read(self.conn, self.eid)['retry_count'], 0)

    def test_gateway_unavailable_during_terminal_cleanup_has_bounded_attempts(self):
        self.terminal()
        with patch.object(gateway, 'connection', side_effect=ConnectionError('offline')) as connect, \
             patch.object(gateway.time, 'sleep') as sleep:
            gateway._watch(self.eid)
        self.assertEqual(connect.call_count, 5)
        self.assertEqual(sleep.call_count, 4)
        self.assertFalse(gateway.active(self.session))
        self.assertEqual(len(ledger.cleanup_pending(self.conn, self.session)), 1)
        self.assertIn('cleanup_failed', ledger.read(self.conn, self.eid)['detail'])

    def test_transient_cleanup_failure_finishes_within_retry_limit(self):
        original_finish = gateway._finish
        def retry_finish(*args):
            if finish.call_count == 1:
                raise ConnectionError('offline')
            return original_finish(*args)
        self.terminal()
        remote = Mock()
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), \
             patch.object(gateway, '_finish', side_effect=retry_finish) as finish, \
             patch.object(gateway.time, 'sleep'), patch.object(wake, '_handle_task_exit'):
            gateway._watch(self.eid)
        self.assertEqual(finish.call_count, 2)
        self.assertFalse(gateway.active(self.session))
        self.assertEqual(ledger.read(self.conn, self.eid)['detail'], '')

    def test_manual_state_stops_automatic_reconciliation(self):
        ledger.uncertain(self.conn, self.eid, 'lost', now=self.start + 151)
        self.assertEqual(ledger.read(self.conn, self.eid)['state'], 'manual')
        remote = Mock()
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'):
            gateway._watch(self.eid)
        remote.rpc.assert_not_called()
        self.assertNotIn(self.eid, gateway._workers)
        # manual 保留安全占用（state != terminal）。
        self.assertTrue(gateway.active(self.session))

    def test_cleanup_pending_blocks_same_session_spawn(self):
        self.terminal()
        with patch.object(gateway, 'connection') as connect:
            result = gateway.spawn('default', 'work', 'sig', None, 'alpha',
                                   bot={'id': 1}, workdir='/w', model_args=[])
        self.assertTrue(result['busy'])
        self.assertEqual(result['detail'], 'gateway cleanup pending')
        connect.assert_not_called()

    def test_stop_retries_paused_cleanup_and_preserves_original_cancel_reason(self):
        ledger.cancel(self.conn, self.eid, 'shutdown')
        self.terminal()
        self.conn.execute("UPDATE hermes_executions SET detail='cleanup_paused' WHERE execution_id=?", (self.eid,))
        self.conn.commit()
        remote = Mock()
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), patch.object(gateway, '_finish', wraps=gateway._finish) as finish, \
             patch.object(gateway.sessions, 'mutate') as rewind, \
             patch.object(gateway, '_start_worker', side_effect=gateway._watch):
            self.assertTrue(gateway.cancel(self.session))
        self.assertFalse(any(c.args and c.args[0] == 'session.mutate' for c in remote.rpc.call_args_list))
        rewind.assert_not_called()
        self.assertFalse(gateway.active(self.session))
        self.assertEqual(ledger.read(self.conn, self.eid)['cancel_reason'], 'shutdown')

    def test_explicit_stop_reopens_exhausted_cleanup_once(self):
        ledger.cancel(self.conn, self.eid, 'shutdown')
        self.terminal()
        self.conn.execute('UPDATE hermes_executions SET retry_count=5,cleanup_deadline=? WHERE execution_id=?',
                          (time.time() - 1, self.eid))
        self.conn.commit()
        remote = Mock()
        thread = Mock()
        thread.start.side_effect = lambda: gateway._watch(self.eid)
        with patch.object(gateway.threading, 'Thread', return_value=thread), \
             patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), patch.object(wake, '_handle_task_exit'):
            self.assertTrue(gateway.cancel(self.session))
        row = ledger.read(self.conn, self.eid)
        self.assertEqual(row['cleanup_pending'], 0)
        self.assertEqual(row['cancel_reason'], 'shutdown')
        self.assertEqual(row['admission_id'], 'a')
        remote.rpc.assert_not_called()
        thread.start.assert_called_once()

    def test_active_cleanup_worker_keeps_existing_budget_on_stop(self):
        self.terminal()
        before = dict(ledger.read(self.conn, self.eid))
        gateway._workers.add(self.eid)
        try:
            with patch.object(gateway.threading, 'Thread') as thread:
                gateway._start_worker(self.eid, retry_cleanup=True)
            thread.assert_not_called()
            self.assertEqual(dict(ledger.read(self.conn, self.eid)), before)
        finally:
            gateway._workers.discard(self.eid)

    def test_stop_reports_terminal_cleanup_separately_from_execution(self):
        from engine import stop
        self.terminal()
        with patch.object(gateway, 'cancel', return_value=False), \
             patch.object(stop, '_release_tasks') as release:
            result = stop._stop_session('default', 'alpha', None)
        self.assertFalse(result['stopped'])
        self.assertIn('会话清理', result['detail'])
        self.assertIn('再次停止', result['detail'])
        release.assert_not_called()

    def test_restart_obeys_persisted_retry_time(self):
        self.terminal()
        now = time.time()
        self.conn.execute('UPDATE hermes_executions SET next_retry_at=? WHERE execution_id=?', (now + 2, self.eid))
        self.conn.commit()
        remote = Mock()
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), patch.object(gateway.time, 'time', return_value=now), \
             patch.object(gateway.time, 'sleep') as sleep, patch.object(wake, '_handle_task_exit'):
            gateway._watch(self.eid)
        sleep.assert_called_once_with(2)
        self.assertEqual(ledger.read(self.conn, self.eid)['cleanup_pending'], 0)

    def test_native_busy_waits_past_error_retry_limit_then_finishes(self):
        self.terminal()
        remote = Mock()
        original_finish = gateway._finish
        count = 0
        def finish(*args):
            nonlocal count
            count += 1
            if count <= 6:
                raise gateway.GatewayRefusal('session_busy')
            return original_finish(*args)
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), patch.object(gateway, '_finish', side_effect=finish), \
             patch.object(gateway.time, 'sleep') as sleep, patch.object(wake, '_handle_task_exit'):
            gateway._watch(self.eid)
        self.assertEqual(count, 7)
        self.assertEqual(sleep.call_count, 6)
        self.assertTrue(all(0 < c.args[0] <= 3 for c in sleep.call_args_list))
        self.assertEqual(ledger.read(self.conn, self.eid)['cleanup_pending'], 0)

    def test_busy_polling_stops_at_persisted_deadline(self):
        self.terminal()
        now = time.time()
        self.conn.execute('UPDATE hermes_executions SET cleanup_deadline=? WHERE execution_id=?', (now + 4, self.eid))
        self.conn.commit()
        remote = Mock()
        def advance(seconds):
            nonlocal now
            now += seconds
        with patch.object(gateway, 'connection', return_value=(remote, '/isolated', ['hermes'])), \
             patch.object(gateway.sessions, 'attach'), \
             patch.object(gateway, '_finish', side_effect=gateway.GatewayRefusal('session_busy')) as finish, \
             patch.object(gateway.time, 'time', side_effect=lambda: now), \
             patch.object(gateway.time, 'sleep', side_effect=advance):
            gateway._watch(self.eid)
        row = ledger.read(self.conn, self.eid)
        self.assertEqual(finish.call_count, 2)
        self.assertEqual(row['retry_count'], 0)
        self.assertEqual(row['cleanup_pending'], 1)
        self.assertIn('cleanup deadline exceeded', row['detail'])

    def test_compacted_rewind_preserves_transcript_and_accepted_rules(self):
        from engine import hermes_prompt_state as prompts
        ledger.cancel(self.conn, self.eid)
        prompts.stage(self.conn, self.eid, 'home', 'sid', 'accepted-rules')
        self.conn.commit()
        self.terminal()
        self.conn.execute('UPDATE hermes_executions SET rewind_target=5 WHERE execution_id=?', (self.eid,))
        self.conn.commit()
        snapshot = {'messages': [], 'running': False, 'pending': []}
        with patch.object(gateway.sessions, 'attach', return_value=snapshot), \
             patch.object(gateway.sessions, 'mutate', side_effect=gateway.GatewayRefusal(
                 'invalid_params', compacted_target=True)) as mutate:
            self.assertTrue(gateway._finish(self.conn, ledger.read(self.conn, self.eid), Mock()))
        self.assertEqual(mutate.call_count, 1)
        row = ledger.read(self.conn, self.eid)
        self.assertEqual(row['cleanup_pending'], 0)
        self.assertEqual(row['detail'], 'rewind_target_compacted; transcript preserved')
        self.assertEqual(self.conn.execute('SELECT state FROM hermes_prompt_updates WHERE execution_id=?',
                                         (self.eid,)).fetchone()[0], 'accepted')
        self.assertEqual(self.conn.execute('SELECT user_hash FROM hermes_prompt_state').fetchone()[0], 'accepted-rules')

    def test_unclassified_rewind_refusal_keeps_cleanup_blocked(self):
        ledger.cancel(self.conn, self.eid)
        self.terminal()
        self.conn.execute('UPDATE hermes_executions SET rewind_target=5 WHERE execution_id=?', (self.eid,))
        self.conn.commit()
        for reason in ('invalid_params', 'session_busy', 'permission_denied'):
            with self.subTest(reason=reason), \
                 patch.object(gateway.sessions, 'attach', return_value={'messages': [], 'running': False, 'pending': []}), \
                 patch.object(gateway.sessions, 'mutate', side_effect=gateway.GatewayRefusal(reason)), \
                 self.assertRaises(gateway.GatewayRefusal):
                gateway._finish(self.conn, ledger.read(self.conn, self.eid), Mock())
        self.assertEqual(ledger.read(self.conn, self.eid)['cleanup_pending'], 1)

    def test_running_native_session_is_not_rewound(self):
        ledger.cancel(self.conn, self.eid)
        row = self.terminal()
        with patch.object(gateway.sessions, 'attach', return_value={'running': True, 'pending': []}), \
             patch.object(gateway.sessions, 'mutate') as mutate, self.assertRaises(gateway.GatewayRefusal):
            gateway._finish(self.conn, row, Mock())
        mutate.assert_not_called()
        self.assertEqual(ledger.read(self.conn, self.eid)['cleanup_pending'], 1)

    def test_compacted_wire_marker_requires_exact_reason_field_and_prefix(self):
        from engine.hermes_gateway_client import GatewayClient, GatewayRefusal
        for reason, field, detail, expected in (
            ('invalid_params', 'target_message_id', 'compacted: summary retained', True),
            ('invalid_params', 'target_message_id', 'message missing', False),
            ('permission_denied', 'target_message_id', 'compacted: summary retained', False),
            ('invalid_params', 'payload', 'compacted: summary retained', False),
        ):
            with self.subTest(reason=reason, field=field, detail=detail):
                client = GatewayClient.__new__(GatewayClient)
                client._condition = threading.Condition()
                client._pending = {}
                client.history_stats = None
                client._sequence = 0
                client._closed = False
                client._socket = Mock()
                def answer(_):
                    client._pending[1] = {'error': {'data': dict(reason=reason, field=field, detail=detail)}}
                client._socket.send.side_effect = answer
                with self.assertRaises(GatewayRefusal) as raised:
                    client.rpc('session.mutate')
                self.assertEqual(raised.exception.compacted_target, expected)
                self.assertNotIn(detail, str(raised.exception))

    def test_close_all_bounds_and_closes_every_viewer(self):
        from engine.hermes_gateway_client import close_all, _register, _unregister

        class FakeClient:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

        a, b = FakeClient(), FakeClient()
        _register(a)
        _register(b)
        try:
            close_all(timeout=5)
        finally:
            _unregister(a)
            _unregister(b)
        self.assertTrue(a.closed)
        self.assertTrue(b.closed)

    def test_terminal_cleanup_does_not_block_engine_exit(self):
        from engine.lifecycle import Shutdown
        self.terminal()
        with patch.object(wake, 'active_runs', return_value=[]):
            self.assertFalse(Shutdown(threading.Event(), Mock())._busy())

    def test_managed_identity_does_not_hide_newer_local_run(self):
        from engine.lifecycle import Shutdown
        controller = Shutdown(threading.Event(), Mock())
        with patch.object(wake, 'active_runs', return_value=[{
                'session': self.session, 'wake_started_at': self.start + 1}]):
            self.assertTrue(controller._busy())

    def test_viewer_connecting_during_shutdown_is_rejected(self):
        from engine.hermes_gateway_client import GatewayClient, GatewayTransportError, close_all
        socket = Mock(subprotocol='hermes-gateway-v1')
        def connect(*args, **kwargs):
            close_all(timeout=.1)
            return socket
        with patch('engine.hermes_gateway_client.ticket', return_value='fixture'), \
             patch('websockets.sync.client.connect', side_effect=connect):
            with self.assertRaises(GatewayTransportError):
                GatewayClient({'api_origin': 'http://127.0.0.1:1'})
        socket.close.assert_called_once()

    def test_shutdown_disconnect_preserves_state_and_failed_shutdown_resumes(self):
        original = dict(ledger.read(self.conn, self.eid))
        entered = threading.Event()
        remote = Mock()
        def first_connect(*args, **kwargs):
            wake._shutting_down.set()
            entered.set()
            raise ConnectionError('viewer closing')
        with patch.object(gateway, 'connection', side_effect=[None]) as connect, \
             patch.object(gateway.sessions, 'attach'), \
             patch.object(gateway, '_finish', return_value=True):
            connect.side_effect = first_connect
            worker = threading.Thread(target=gateway._watch, args=(self.eid,), daemon=True)
            worker.start()
            try:
                self.assertTrue(entered.wait(2))
                self.assertEqual(dict(ledger.read(self.conn, self.eid)), original)
                self.terminal()
                connect.side_effect = None
                connect.return_value = (remote, '/isolated', ['hermes'])
                wake._shutting_down.clear()
                worker.join(2)
                self.assertFalse(worker.is_alive())
            finally:
                wake._shutting_down.clear()
                worker.join(2)

    def test_close_all_respects_total_budget_when_close_hangs(self):
        from engine.hermes_gateway_client import close_all, _register, _unregister

        class HangingClient:
            def close(self):
                time.sleep(30)

        client = HangingClient()
        _register(client)
        start = time.monotonic()
        try:
            close_all(timeout=0.5)
        finally:
            _unregister(client)
        self.assertLess(time.monotonic() - start, 2)


if __name__ == '__main__':
    unittest.main()
