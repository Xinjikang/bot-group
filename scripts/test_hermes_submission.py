"""Admission recovery with a synthetic durable gateway and a real isolated engine DB."""
from contextlib import ExitStack
import time
import unittest
from unittest.mock import Mock, patch

from engine import db, hermes_gateway as gateway, hermes_gateway_ledger as ledger
from engine import hermes_session_auth, hermes_submission as recovery, wake
from engine.hermes_gateway_client import GatewayRefusal, GatewayTransportError
from scripts.unified_test_support import isolated_database


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(isolated_database())
        self.conn = db.get_connection()
        stack.callback(self.conn.close)
        self.session = wake.session_name('default', 'work', None, 'alpha')
        stack.enter_context(patch('engine.auth.signing_keys', return_value=(1, {1: b'fixture-key'})))
        self.bot = db._ensure_hermes_bot(self.conn, 'default')
        self.conn.execute("INSERT INTO session_bindings(project,bot_id,profile,kind,thread_id,session_id,"
                          "runtime,generation,title,updated_at) VALUES('alpha',?,'default','work',0,'sid',"
                          "'hermes',0,?,?)", (self.bot, self.session, db.now_iso()))
        self.conn.commit()
        self.description = dict(profile_id='profile', instance_id='owner',
                                capabilities=['durable-admission-v1', 'acp-session-mcp-v1'])
        self.snapshot = dict(session_id='sid', running=False, pending=[], info={'source': 'acp'})
        self.receipt = dict(ref=dict(profile_id='profile', session_id='sid'), admission_id='native',
                            status='terminal', outcome='completed', authority_epoch=1, execution_generation=7)
        self.sends, self.calls, self.admissions = [], [], {}
        self.first_failure = 'lost'
        self.fail_reads = 0
        self.fail_replays = False
        self.client = Mock()
        self.client.rpc.side_effect = self.rpc
        self.connect = stack.enter_context(patch.object(gateway, 'connection',
            side_effect=lambda *a, **kw: (gateway.RelayLease(self.client), 'default', [])))
        for p in (patch.object(gateway, '_start_worker'), patch.object(wake, '_running_sessions', set()),
                  patch.object(wake, '_running_wakes', {}), patch.object(wake, '_intentional_stops', set()),
                  patch.object(wake, 'wake_system_prompt', return_value='original rules'),
                  patch.object(hermes_session_auth, 'configure', return_value=self.snapshot),
                  patch('engine.browser_resources.register'), patch.object(wake, '_handle_task_exit'),
                  patch('engine.heartbeat.on_exit'), patch.object(gateway.time, 'sleep')):
            stack.enter_context(p)
        self.backoff = stack.enter_context(patch.object(recovery, 'wait'))
        self.backoff.side_effect = self.limit_waits

    def limit_waits(self, *args):
        if self.backoff.call_count > 8:
            self.fail('unbounded retries')

    def rpc(self, method, **params):
        self.calls.append(method)
        if method == 'runtime.describe':
            return self.description
        if method == 'session.resume':
            return self.snapshot
        if method == 'prompt.submit':
            self.sends.append(params)
            sid = params['submission_id']
            if len(self.sends) == 1:
                saved = self.conn.execute('SELECT * FROM hermes_pending_submissions').fetchone()
                self.assertEqual(saved['prompt'], params['text'])
                if self.first_failure == 'unsent':
                    raise GatewayTransportError('closed before send')
                if self.first_failure == 'invalid':
                    raise GatewayRefusal('invalid_params')
            self.admissions.setdefault(sid, params.copy())
            if self.admissions[sid] != params:
                raise GatewayRefusal('admission_conflict')
            if len(self.sends) == 1 or self.fail_replays:
                raise GatewayTransportError('reply lost')
            return self.receipt
        if method == 'prompt.receipt':
            self.assertEqual(params['admission_id'], 'native')
            self.assertTrue(params['include_result'])
            if self.fail_reads:
                self.fail_reads -= 1
                raise GatewayTransportError('read lost')
            return self.receipt
        raise AssertionError(method)

    def start(self):
        gateway.spawn('default', 'work', 'original input', None, 'alpha',
                      bot={'id': self.bot}, workdir='fixture', model_args=[])
        self.eid = self.conn.execute('SELECT execution_id FROM hermes_executions').fetchone()[0]
        self.assertEqual(len(self.sends), 1)
        self.assertEqual(self.sends[0]['text'], 'original rules\n\noriginal input')

    def row(self):
        return ledger.read(self.conn, self.eid)

    def assert_cleared(self):
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM hermes_pending_submissions').fetchone()[0], 0)

    def assert_finished(self):
        row = self.row()
        self.assertEqual((row['state'], row['outcome'], row['cleanup_pending']), ('terminal', 'completed', 0))
        self.assertEqual(len(self.admissions), 1)
        self.assertEqual(row['admission_id'], 'native')
        self.assertEqual(gateway.process_state(self.session), [])
        self.assertNotIn(self.session, wake._running_sessions)
        self.assertNotIn(self.session, wake._running_wakes)
        self.assertEqual(self.conn.execute('SELECT exit_code FROM wake_runs').fetchone()[0], 0)
        self.assert_cleared()

    def test_unsent_reconnect_delivers_one_original_input(self):
        self.first_failure = 'unsent'
        self.start()
        self.assertFalse(self.admissions)
        self.connect.side_effect = [gateway.RelayOffline('offline'), (gateway.RelayLease(self.client), 'default', [])]
        gateway._watch(self.eid)
        self.assertEqual(self.sends, [self.sends[0]] * 2)
        self.backoff.assert_called_once()
        self.assert_finished()

    def test_lost_terminal_after_restart_and_lost_full_receipt(self):
        self.start()
        self.fail_reads = 1
        db.recover_on_startup(self.conn)
        wake._running_sessions.clear()
        wake._running_wakes.clear()
        gateway.recover()
        gateway._watch(self.eid)
        self.assertEqual(self.sends, [self.sends[0]] * 2)
        self.assertEqual(self.calls.count('prompt.receipt'), 2)
        self.assert_finished()

    def test_pending_input_finds_receipt_without_another_submit(self):
        self.start()
        self.snapshot.update(running=True, pending=[dict(self.receipt, status='started',
                                                       input_id=self.row()['submission_id'])])
        gateway._watch(self.eid)
        self.assertEqual(len(self.sends), 1)
        self.assert_finished()

    def test_cancel_during_reconnect_can_only_read(self):
        self.start()
        before = self.row()
        original = self.client.rpc.side_effect
        def cancel(method, **params):
            if method == 'runtime.describe':
                ledger.cancel(self.conn, self.eid)
            return original(method, **params)
        self.client.rpc.side_effect = cancel
        recovery.recover(gateway.RelayLease(self.client), self.conn, before, self.snapshot, remote=True)
        self.assert_cleared()
        self.assertEqual(len(self.sends), 1)
        self.assertEqual(self.row()['cancel_reason'], 'user')

    def test_cancelled_pending_uses_original_receipt(self):
        self.start()
        ledger.cancel(self.conn, self.eid)
        self.snapshot['pending'] = [dict(self.receipt, status='queued', input_id=self.row()['submission_id'])]
        self.snapshot['messages'] = []
        self.client.rpc.side_effect = lambda method, **kw: (
            dict(self.snapshot, pending=[]) if method == 'session.resume' and not kw.get('omit_messages')
            else self.rpc(method, **kw))
        gateway._watch(self.eid)
        self.assertEqual(len(self.sends), 1)
        self.assert_finished()

    def test_wire_reconnect_replays_exact_payload_then_reads_terminal(self):
        from scripts.test_hermes_rpc_recovery import wire
        self.start()
        received = []

        def respond(socket, call):
            received.append(call)
            if call['method'] == 'runtime.describe':
                return self.description
            if call['method'] == 'session.resume':
                return self.snapshot
            return self.receipt

        with wire(respond) as (lease, *_):
            self.connect.side_effect = lambda *a, **kw: (gateway.RelayLease(lease), 'default', [])
            gateway._watch(self.eid)
        self.assertEqual([r['method'] for r in received],
                         ['session.resume', 'runtime.describe', 'prompt.submit', 'prompt.receipt'])
        self.assertEqual(received[2]['params'], self.sends[0])
        self.assertEqual(received[3]['params'], dict(session_id='sid', admission_id='native', include_result=True))
        self.assert_finished()

    def test_held_or_busy_session_does_not_receive_an_extra_input(self):
        self.start()
        for extra in (dict(queue_held=True), dict(running=True), dict(pending=[dict(input_id='foreign')])):
            recovery.recover(gateway.RelayLease(self.client), self.conn, self.row(),
                             dict(self.snapshot, **extra), remote=True)
        self.assertEqual(len(self.sends), 1)
        self.assertEqual(self.conn.execute('SELECT retries FROM hermes_pending_submissions').fetchone()[0], 0)

    def test_first_dispatch_after_stop_is_known_unsent(self):
        from scripts.test_hermes_rpc_recovery import wire
        from engine.hermes_gateway_client import prompt_send_guard
        sent = []
        with wire(lambda socket, call: sent.append(call) or self.receipt) as (lease, *_):
            rpc = self.client.rpc.side_effect

            def stop(method, **params):
                if method == 'prompt.submit':
                    eid = self.conn.execute('SELECT execution_id FROM hermes_executions').fetchone()[0]
                    ledger.cancel(self.conn, eid)
                    return lease.rpc(method, **params)
                return rpc(method, **params)

            self.client.rpc.side_effect = stop
            guard = prompt_send_guard.get()
            gateway.spawn('default', 'work', 'fixture', None, 'alpha',
                          bot={'id': self.bot}, workdir='fixture', model_args=[])
            self.assertIs(prompt_send_guard.get(), guard)
        self.eid = self.conn.execute('SELECT execution_id FROM hermes_executions').fetchone()[0]
        gateway._watch(self.eid)
        self.assertEqual(sent, [])
        self.assertEqual((self.row()['outcome'], self.row()['cleanup_pending']), ('not_submitted', 0))
        self.assert_cleared()

    def test_stop_between_claim_and_socket_send(self):
        from scripts.test_hermes_rpc_recovery import wire
        self.start()
        sent = []
        with wire(lambda socket, call: sent.append(call) or self.receipt) as (lease, *_):
            row = self.row()
            pending = self.conn.execute('SELECT * FROM hermes_pending_submissions').fetchone()
            self.assertTrue(recovery._claim(self.conn, row, pending))
            ledger.cancel(self.conn, self.eid)
            with self.assertRaises(GatewayTransportError):
                recovery.submit(lease, self.conn, row, pending['prompt'], retry=True)
        self.assertEqual(sent, [])
        self.assert_cleared()

    def test_wrong_session_in_pending_does_not_pin_an_admission(self):
        self.start()
        self.snapshot['pending'] = [dict(self.receipt, input_id=self.row()['submission_id'],
                                         ref=dict(session_id='other', profile_id='profile'))]
        gateway._watch(self.eid)
        self.assertEqual((self.row()['state'], self.row()['admission_id']), ('manual', None))
        self.assertEqual(len(self.sends), 1)

    def test_healthy_status_resets_only_the_offline_window(self):
        self.start()
        receipt = dict(self.receipt, status='started', outcome=None)
        ledger.apply_receipt(self.conn, self.eid, receipt)
        now = time.time() + 3600
        ledger.uncertain(self.conn, self.eid, 'lost', now=now)
        self.assertEqual(self.row()['state'], 'unknown')
        ledger.apply_receipt(self.conn, self.eid, receipt, now=now + 1)
        self.assertIsNone(self.row()['uncertain_since'])
        ledger.uncertain(self.conn, self.eid, 'lost', now=now + 600)
        ledger.uncertain(self.conn, self.eid, 'lost', now=now + 600 + ledger.UNKNOWN_BUDGET)
        self.assertEqual(self.row()['state'], 'manual')

    def test_changed_topic_turn_blocks_replay(self):
        self.start()
        self.conn.execute("UPDATE hermes_executions SET kind='chat',thread_id=77,round=2")
        self.conn.execute("INSERT INTO threads(id,project,title,creator,members,status,round,turn_profile,"
                          "created_at,last_active_at) VALUES(77,'alpha','t','user',?,'open',3,'default',?,?)",
                          ('["default"]', db.now_iso(), db.now_iso()))
        self.conn.commit()
        gateway._watch(self.eid)
        self.assertEqual((self.row()['detail'], len(self.sends)), ('recovery_ownership_changed', 1))

    def test_chat_lost_reply_settles_only_original_mention_and_releases_turn(self):
        from engine import relay
        tid = self.conn.execute("INSERT INTO threads(project,title,creator,members,status,round,turn_profile,"
                                "created_at,last_active_at) VALUES('alpha','t','user',?,'open',2,'default',?,?)",
                                ('["default","user"]', db.now_iso(), db.now_iso())).lastrowid
        self.session = wake.session_name('default', 'chat', tid, 'alpha')
        self.conn.execute("UPDATE session_bindings SET kind='chat',thread_id=?,title=?", (tid, self.session))
        self.conn.execute("UPDATE messages SET thread_id=? WHERE id=1", (tid,))
        self.conn.execute("INSERT INTO inbox(profile,message_id,status) VALUES('default',1,'pending')")
        self.conn.commit()
        relay.upsert_offline_mention(self.conn, message_id=1, member='default', project='alpha', thread_id=tid)
        with patch.object(wake, '_finalize_injection_signal', return_value=('original input', [1])):
            gateway.spawn('default', 'chat', None, tid, 'alpha',
                          bot={'id': self.bot}, workdir='fixture', model_args=[])
        self.eid = self.conn.execute('SELECT execution_id FROM hermes_executions').fetchone()[0]
        before = relay.read_offline_mention(self.conn, 1, 'default')
        self.assertEqual((before['state'], before['submission_id']), ('offline_waiting', self.row()['submission_id']))
        with patch('engine.heartbeat.on_exit') as exit_turn:
            gateway._watch(self.eid)
        self.assertTrue(exit_turn.call_args.kwargs['advance'])
        self.assertEqual(relay.read_offline_mention(self.conn, 1, 'default')['state'], 'submitted')
        self.assertEqual(self.sends, [self.sends[0]] * 2)
        self.assert_finished()

    def test_offline_after_terminal_preserves_cleanup_attempts(self):
        self.start()
        ledger.apply_receipt(self.conn, self.eid, self.receipt)
        self.connect.side_effect = [gateway.RelayOffline('offline'), (gateway.RelayLease(self.client), 'default', [])]
        gateway._watch(self.eid)
        self.assertEqual(self.backoff.call_args.args[0]['retry_count'], 0)
        self.assert_finished()

    def test_cancelled_with_no_pending_input_never_replays(self):
        self.start()
        ledger.cancel(self.conn, self.eid)
        recovery.recover(gateway.RelayLease(self.client), self.conn, self.row(), self.snapshot, remote=True)
        self.assertEqual(len(self.sends), 1)
        self.assertIsNone(self.row()['admission_id'])
        self.assert_cleared()

    def test_wrong_profile_or_instance_blocks_replay(self):
        self.start()
        self.description['instance_id'] = 'replacement'
        gateway._watch(self.eid)
        self.assertEqual((self.row()['state'], len(self.sends)), ('manual', 1))
        self.assert_cleared()

    def test_revoked_grant_blocks_replay(self):
        self.start()
        self.conn.execute('UPDATE hermes_session_grants SET revoked=1')
        self.conn.commit()
        gateway._watch(self.eid)
        self.assertEqual((self.row()['state'], len(self.sends)), ('manual', 1))

    def test_expired_budget_does_not_connect(self):
        self.start()
        self.conn.execute('UPDATE hermes_executions SET reconcile_deadline=?', (time.time() - 1,))
        self.conn.commit()
        self.connect.reset_mock()
        gateway._watch(self.eid)
        self.connect.assert_not_called()
        self.assertEqual(self.row()['state'], 'manual')
        self.assert_cleared()

    def test_transport_budget_survives_restarts(self):
        self.start()
        self.fail_replays = True
        self.conn.execute('UPDATE hermes_pending_submissions SET retries=?', (recovery.MAX_REPLAYS - 1,))
        self.conn.commit()
        gateway._watch(self.eid)
        self.assertEqual((self.row()['state'], len(self.sends)), ('manual', 2))
        self.assert_cleared()

    def test_invalid_submit_never_retries_or_needs_remote_cleanup(self):
        self.first_failure = 'invalid'
        self.start()
        self.connect.reset_mock()
        gateway._watch(self.eid)
        self.connect.assert_not_called()
        self.assertEqual((self.row()['outcome'], self.row()['cleanup_pending']), ('not_submitted', 0))
        self.assert_cleared()


class RetryTests(unittest.TestCase):
    def test_restore_before_wait_is_not_lost_and_delays_are_bounded(self):
        row = dict(profile='synthetic', state='unknown', cancel_reason=None, admission_id='a')
        seen = recovery.version(row['profile'])
        recovery.notify(row['profile'])
        with patch.object(recovery._ready, 'wait', side_effect=AssertionError('lost notification')):
            recovery.wait(row, seen, 5, True)
        with patch.object(recovery.time, 'sleep') as sleep:
            for n in range(1, 8):
                recovery.wait(row, seen, n, False)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [1, 2, 4, 8, 15, 15, 15])
