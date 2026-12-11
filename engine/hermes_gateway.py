"""Gateway execution ownership and reconciliation using official Hermes interfaces."""
from __future__ import annotations

import json
from datetime import datetime
import logging
import sqlite3
from pathlib import Path
import threading
import time
import uuid

from . import db, hermes_runtime
from . import hermes_gateway_ledger as ledger, hermes_gateway_sessions as sessions
from . import hermes_prompt_state as prompt_state
from . import hermes_submission as submission
from . import hermes_startup as startup
from .hermes_gateway_client import (GatewayClient, GatewayRefusal, GatewayTransportError,
                                    GatewayUnavailable, discover, ensure)

logger = logging.getLogger(__name__)
_workers = set()
_manual_retries = set()
_lock = threading.Lock()


def enabled():
    from .session_adapter import _hermes_home
    return hermes_runtime.gateway_source(hermes_runtime.source_directory(_hermes_home()))


class RelayOffline(GatewayUnavailable):
    """The remote member has no live relay connection."""


def _relay_lease(profile, *, on_event=None):
    """远程 relay 成员：从活跃插件连接开一条流，包装成 Lease 兼容接口。"""
    from . import relay_server
    from . import relay
    conn = db.get_connection()
    try:
        online = relay.is_online(conn, profile)
    finally:
        conn.close()
    if not online:
        raise RelayOffline('remote member relay offline: ' + profile)
    transport = relay_server.open_transport(profile)
    if transport is None:
        raise RelayOffline('remote member relay link absent: ' + profile)
    endpoint = {'profile_id': profile, 'instance_id': 'relay-' + profile,
                'runtime_protocol': 1, 'api_origin': '', 'control_home': '',
                'code_sha': '', 'authority_epoch': 1}
    return RelayLease(GatewayClient(endpoint, on_event=on_event, transport=transport),
                      transport=transport)


class RelayLease:
    """远程 transport 的 Lease 兼容包装（rpc/endpoint/close）。"""
    def __init__(self, client: GatewayClient, transport=None):
        self.client = client
        self.transport = transport
        self.closed = False

    @property
    def endpoint(self):
        return self.client.endpoint

    def rpc(self, method, **params):
        if self.closed:
            raise GatewayTransportError('relay lease closed')
        return self.client.rpc(method, **params)

    def request_mcp_snapshot(self, timeout=10.0):
        """configure 前同步问询远端 MCP 实际摘要（manager node1981 ③）。
        无 transport 能力（异常构造）返回 None。"""
        if self.closed:
            return None
        requester = getattr(self.transport, 'request_mcp_snapshot', None)
        if requester is None:
            return None
        return requester(timeout)

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def remote_member(profile):
    from . import relay
    conn = db.get_connection()
    try:
        return relay.read_node(conn, profile, include_removed=True) is not None
    finally:
        conn.close()


def connection(profile, *, home=None, command=None, read_only=False, on_event=None, history=False):
    from . import bot_identity, hermes_connections
    from .session_adapter import _hermes_home
    if remote_member(profile):
        return _relay_lease(profile, on_event=on_event), str(Path(profile)), []
    home = Path(home) if home else bot_identity.hermes_home(profile, _hermes_home())
    if history:
        # Transcript reads own their socket and cannot interrupt admission RPCs.
        client = hermes_connections.open_connection(home, [], on_event, allow_start=False,
            revision=hermes_connections.installed_revision(), max_message_bytes=64 * 1024 * 1024)
        return client, home, []
    command = command or ([] if read_only else hermes_runtime.command())
    return hermes_connections.acquire(home, command, callback=on_event, business=not read_only), home, command


def _binding(conn, client, bot, project, profile, kind, thread_id, title, workdir, model_args, remote_workspace=None):
    from . import wake
    key = (project, bot['id'], kind, thread_id or 0)
    row = conn.execute('SELECT * FROM session_bindings WHERE project=? AND bot_id=? AND kind=? AND thread_id=?', key).fetchone()
    if row:
        if row['runtime'] != 'hermes':
            raise GatewayRefusal('session_runtime_mismatch')
        if row['switching']:
            raise GatewayRefusal('session_switch_pending')
        snapshot = sessions.attach(client, row['session_id'], **sessions.state_resume_options(client))
    else:
        found = sessions.initialization_rpc(client, 'session.list', title=title)['sessions']
        if len(found) > 1:
            raise GatewayRefusal('ambiguous_session_title')
        if found:
            snapshot = sessions.attach(client, found[0]['session_id'], **sessions.state_resume_options(client))
        else:
            prompt = wake.wake_system_prompt(kind, project, workdir, remote_workspace=remote_workspace)
            request_id = uuid.uuid5(uuid.NAMESPACE_URL, repr(key) + ':' + prompt_state.digest(prompt)).hex
            snapshot = sessions.new(client, title=title, workdir=workdir, system_prompt=prompt,
                                    model_args=model_args, request_id=request_id)
            prompt_state.created(conn, client.endpoint['profile_id'], snapshot['session_id'], prompt)
    if snapshot['info']['source'] != 'acp':
        old_sid = snapshot['session_id']
        snapshot = sessions.migrate_legacy(client, snapshot, workdir=workdir or snapshot['info']['cwd'])
        conn.execute('INSERT OR IGNORE INTO hermes_session_migrations VALUES(?,?,?,?)',
                     (profile, old_sid, snapshot['session_id'], time.time()))
    conn.execute("INSERT INTO session_bindings(project,bot_id,profile,kind,thread_id,session_id,runtime,generation,title,updated_at) "
        "VALUES(?,?,?,?,?,?,'hermes',0,?,?) ON CONFLICT(project,bot_id,kind,thread_id) DO UPDATE SET "
        "session_id=excluded.session_id,switching=0,updated_at=excluded.updated_at",
        (project, bot['id'], profile, kind, thread_id or 0, snapshot['session_id'], title, db.now_iso()))
    conn.commit()
    return snapshot


def active(session):
    conn = db.get_connection()
    try:
        return bool(ledger.active(conn, session))
    finally:
        conn.close()


def process_state(session, profile=None):
    """Gateway ownership has no per-execution OS process to terminate.

    profile 传入时（调度路径），引擎记录判空闲的两条路径（无记录继续进程查询 /
    terminal 清空判空闲）均先核对 Hermes 原生 running/pending——异步子任务回调驱动的
    自发续跑没有 hermes_executions 记录，仅按引擎记录会漏判 busy，投递 attach 才发现
    原生占用导致任务反复退回、后方会话饥饿（req#142）。
    """
    conn = db.get_connection()
    try:
        row = conn.execute('SELECT state,cleanup_pending,started_at FROM hermes_executions '
                           'WHERE session=? ORDER BY started_at DESC LIMIT 1', (session,)).fetchone()
        if row is None:
            idle = False
        else:
            latest = conn.execute('SELECT MAX(started_at) FROM wake_runs WHERE session=?', (session,)).fetchone()[0]
            if latest is not None and latest > row['started_at']:
                idle = False
            elif row['state'] == 'terminal' and not row['cleanup_pending']:
                idle = []
            else:
                return None
        if profile is not None:
            native = _native_session_state(conn, profile, session)
            if native is not False:
                return native
        return idle
    except sqlite3.OperationalError as exc:
        if 'no such table' in str(exc):
            return False
        raise
    finally:
        conn.close()


# 原生状态预检查的查询超时与缓存边界（req#142）：短 TTL 按原生会话 + 绑定代次隔离，
# /new 换 session_id、绑定切换升 generation 均自然失效；空闲缓存期间的竞态由
# spawn 阶段 attach 复核兜底。查询失败按指数退避缓存「暂缓」，避免网关不可用时
# 每次队列 tick 都吃满查询超时拖垮其他 runtime 的调度。
_NATIVE_QUERY_TIMEOUT = 5.0        # 秒：单次原生状态查询超时（超时/断连只暂缓目标会话）
_NATIVE_CACHE_TTL = 3.0            # 秒：idle/busy 结果缓存有效期
_NATIVE_FAIL_BACKOFF_BASE = 3.0    # 秒：查询失败退避基数（3,6,12,24…）
_NATIVE_FAIL_BACKOFF_CAP = 30.0    # 秒：查询失败退避上限（网关恢复后至多延迟 30s 恢复调度）
_native_cache = {}                 # {(session_id, generation): (state, expires_at, fails)}
_native_cache_lock = threading.Lock()


def _binding_for_engine_session(conn, profile, session):
    """按引擎会话名反查 Hermes 绑定行（profile 过滤，行数有限）。

    引擎会话名由 (profile, kind, thread_id, project) 派生，绑定行携带同一组字段，
    重建会话名逐一比对即可，无需解析字符串。
    """
    from . import wake
    rows = conn.execute("SELECT * FROM session_bindings WHERE profile=? AND runtime='hermes'",
                        (profile,)).fetchall()
    for row in rows:
        if wake.session_name(row['profile'], row['kind'], row['thread_id'] or None, row['project']) == session:
            return row
    return None


def _native_session_state(conn, profile, session):
    """Hermes 原生 running/pending 预检查（req#142）。

    返回 False=原生空闲（沿用既有判空闲路径）；None=原生忙或查询失败/未知（只暂缓
    本会话，调用方按 busy 跳过本次调度；其他会话不受影响）。非 Hermes 托管会话
    无绑定行，返回 False 沿用既有进程查询。

    只读观察租约在 finally 释放（Pool.sweep 依赖 entry.leases 空集做空闲回收），
    共享物理连接保持池契约；观察走 Lease.rpc（保留 gate 序列化、订阅登记与传输
    失败处理，timeout 为传输层显式参数而非 wire 参数），超时/断连只暂缓本会话。
    """
    binding = _binding_for_engine_session(conn, profile, session)
    if binding is None:
        return False
    if binding['switching']:
        return None  # /new 切换进行中：暂缓投递
    # Legacy CLI hosts use scoped OS process checks for their existing bindings.
    if not enabled():
        return False
    key = (binding['session_id'], binding['generation'])
    with _native_cache_lock:
        hit = _native_cache.get(key)
    if hit is not None and hit[1] > time.monotonic():
        return False if hit[0] == 'idle' else None
    lease = None
    try:
        lease, _, _ = connection(profile, read_only=True)
        snapshot = lease.rpc('session.resume', session_id=binding['session_id'],
                             omit_messages=True, timeout=_NATIVE_QUERY_TIMEOUT)
        running = snapshot.get('running')
        pending = snapshot.get('pending')
        if running is None and pending is None:
            return _native_cache_failure(key, 'missing_state')
        state = 'busy' if (running or pending) else 'idle'
    except (GatewayTransportError, GatewayRefusal) as exc:
        # 超时/断连/会话不存在：只暂缓本会话，不按空闲放行
        reason = exc.reason if isinstance(exc, GatewayRefusal) else 'transport_error'
        return _native_cache_failure(key, reason)
    except Exception as exc:  # noqa: BLE001
        logger.exception('native session state query failed for %s', session)
        return _native_cache_failure(key, type(exc).__name__)
    finally:
        if lease is not None:
            lease.close()
    with _native_cache_lock:
        _native_cache[key] = (state, time.monotonic() + _NATIVE_CACHE_TTL, 0)
    return False if state == 'idle' else None


def _native_cache_failure(key, detail):
    """查询失败：退避从失败完成时起算（查询超时可能长于首档退避），成功即清零。"""
    now = time.monotonic()
    with _native_cache_lock:
        previous = _native_cache.get(key)
        fails = (previous[2] if previous else 0) + 1
        ttl = min(_NATIVE_FAIL_BACKOFF_BASE * (2 ** min(fails - 1, 4)), _NATIVE_FAIL_BACKOFF_CAP)
        first = previous[4] if previous and previous[0] == 'error' else now
        # Only protocol codes/type names enter public diagnostics, never RPC payloads.
        reason = detail if isinstance(detail, str) and detail.isidentifier() else 'query_error'
        _native_cache[key] = ('error', now + ttl, fails, reason, first)
    return None


def _native_busy_feedback(conn, session_id):
    """attach 复核发现原生 running/pending：回写观察缓存，下一轮预检查直接判忙。

    预检查缓存仍持空闲时 spawn attach 才会发现原生忙（空闲窗口内新执行启动的竞态）；
    回写使退回后同一 TTL 窗口内的调度立即跳过本会话，不再反复占队首（req#142）。
    """
    rows = conn.execute('SELECT session_id,generation FROM session_bindings WHERE session_id=?',
                        (session_id,)).fetchall()
    if not rows:
        return
    now = time.monotonic()
    with _native_cache_lock:
        for row in rows:
            _native_cache[(row['session_id'], row['generation'])] = ('busy', now + _NATIVE_CACHE_TTL, 0)


def _publish(row):
    from . import wake, events
    run = {key: row[key] for key in ('session', 'project', 'profile', 'kind', 'thread_id', 'parent_id', 'round')}
    run.update(wake_started_at=row['started_at'], spawned_at=datetime.fromtimestamp(row['started_at']).isoformat(),
               channel='hermes-gateway', state=row['state'], cancel_reason=row['cancel_reason'])
    with wake._session_lock:
        wake._running_sessions.add(row['session'])
        if row['state'] == 'waiting_delegation':
            wake._running_wakes.pop(row['session'], None)
            return
        wake._running_wakes[row['session']] = run
        if row['cancel_reason'] == 'user':
            wake._intentional_stops.add(row['session'])
    events.bus.publish('wake.spawned', run)


def _sync_run_state(row):
    """Publish durable status only to the matching execution snapshot."""
    from . import wake
    with wake._session_lock:
        run = wake._running_wakes.get(row['session'])
        if run and run['wake_started_at'] == row['started_at']:
            run.update(state=row['state'], cancel_reason=row['cancel_reason'])


def _sync_delegation_state(conn, row):
    from . import hermes_delegations, wake, heartbeat
    if hermes_delegations.waiting(conn, row):
        with wake._session_lock:
            was_running = wake._running_wakes.pop(row['session'], None)
            wake._running_sessions.add(row['session'])
        if was_running:
            beat = conn.execute('SELECT pid FROM wake_runs WHERE session=? AND started_at=?',
                                (row['session'], row['started_at'])).fetchone()
            heartbeat.on_exit(row['profile'], pid=(beat['pid'] or 0) if beat else 0,
                              thread_id=row['thread_id'], advance=False)
    elif row['state'] not in ('terminal', 'manual'):
        with wake._session_lock:
            published = row['session'] in wake._running_wakes
        if not published:
            _publish(row)


def spawn(profile, kind, signal, thread_id, project, *, bot, workdir, model_args,
          bound_task=None, job_id=None, trigger_msg_id=None, remote_workspace=None):
    from . import wake, browser_resources, hermes_session_auth
    session = wake.session_name(profile, kind, thread_id, project)
    client = None
    row = None
    attempted = False
    conn = db.get_connection()
    session_lock = hermes_session_auth.lock_for(session)
    session_lock.acquire()
    injected_ids: list[int] = []
    try:
        if ledger.active(conn, session):
            from . import hermes_delegations
            direct = hermes_delegations.direct_wait(conn, profile, project, trigger_msg_id) if kind == 'work' else None
            if direct:
                prior, message_id = direct
                text, _ = wake._finalize_injection_signal(profile, kind, thread_id, project,
                                                          message_id, prior['task_id'], [])
                if not hermes_delegations.enqueue_direct(conn, prior, message_id, text):
                    return {'ok': False, 'busy': True, 'detail': 'delegation wait changed during delivery'}
                _start_worker(prior['execution_id'])
                return {'ok': True, 'channel': 'hermes-gateway', 'detail': 'direct message queued for delegation wait'}
            return {'ok': False, 'busy': True, 'detail': 'gateway execution still active'}
        if ledger.cleanup_pending(conn, session):
            return {'ok': False, 'busy': True, 'detail': 'gateway cleanup pending'}
        with startup.phase(profile, project, session, 'connect'):
            client, home, command = connection(profile)
        with startup.phase(profile, project, session, 'bind'):
            description = sessions.initialization_rpc(client, 'runtime.describe')
            if not {'durable-admission-v1', 'acp-session-mcp-v1'} <= set(description['capabilities']):
                raise GatewayRefusal('gateway_capabilities_unavailable')
            snapshot = _binding(conn, client, bot, project, profile, kind, thread_id, session, workdir, model_args, remote_workspace)
            if workdir is None:
                workdir = snapshot['info']['cwd']
        if snapshot['running'] or snapshot['pending']:
            # attach 复核发现原生忙：回写观察缓存，退回后同一 TTL 窗口内不再反复占队首
            _native_busy_feedback(conn, snapshot['session_id'])
            return {'ok': False, 'busy': True, 'detail': 'native session has pending execution'}
        grant = hermes_session_auth.grant(conn, project=project, profile=profile, bot_id=bot['id'],
            kind=kind, thread_id=thread_id, session=session, home=home, command=command,
            workdir=workdir, model_args=model_args)
        try:
            with startup.phase(profile, project, session, 'configure'):
                refresh = startup.force_refresh(conn, job_id)
                snapshot = hermes_session_auth.configure(conn, grant, client, snapshot,
                                                        **({'force_mcp': True} if refresh else {}))
        except Exception as exc:
            pending = conn.execute('SELECT pending_generation FROM hermes_session_grants WHERE ' +
                                   hermes_session_auth.WHERE, hermes_session_auth.key(grant)).fetchone()
            if pending and pending['pending_generation'] is not None:
                _native_busy_feedback(conn, snapshot['session_id'])
                hermes_session_auth.log_deferred(grant, 'configure', exc)
                return {'ok': False, 'busy': True, 'detail': 'gateway session credential handoff pending'}
            raise
        if snapshot['running'] or snapshot['pending']:
            _native_busy_feedback(conn, snapshot['session_id'])
            return {'ok': False, 'busy': True, 'detail': 'native session became busy during initialization'}
        relay_inputs = None
        if signal is None and remote_workspace is not None and kind == 'work':
            # Serialize withdrawal with the final snapshot and its execution record.
            conn.execute('BEGIN IMMEDIATE')
            relay_inputs = wake._snapshot_pending(conn, profile, kind, thread_id, project)
            if not relay_inputs and bound_task is None and job_id is not None:
                job = conn.execute('SELECT trigger FROM wake_jobs WHERE id=?', (job_id,)).fetchone()
                if (job and job['trigger'] in ('@msg', 'scan:group')
                        and not wake._requirement_signal(conn, profile, kind, project)):
                    conn.rollback()
                    return {'ok': True, 'detail': 'No pending message remains for delivery'}
        if signal is None:
            signal, injected_ids = wake._finalize_injection_signal(profile, kind, thread_id, project,
                                                                   trigger_msg_id, bound_task, [],
                                                                   snapshot=relay_inputs)
        elif bound_task is not None:
            signal += wake._TASK_SUFFIX.format(task_id=bound_task)
        current_prompt = wake.wake_system_prompt(kind, project, workdir, remote_workspace=remote_workspace)
        prompt_hash = prompt_state.pending_hash(conn, description['profile_id'], snapshot['session_id'], current_prompt)
        if prompt_hash is not None:
            signal = current_prompt + '\n\n' + signal
        start = time.time()
        floor = conn.execute('SELECT COALESCE(MAX(id),0) FROM events').fetchone()[0]
        topic = conn.execute('SELECT turn_parent_id,round FROM threads WHERE id=? AND project=?',
                             (thread_id, project)).fetchone() if thread_id is not None else None
        conn.execute('INSERT INTO wake_runs(session,started_at,project,profile,thread_id,runtime_session_id,bot_id,runtime) '
                     "VALUES(?,?,?,?,?,?,?,'hermes')", (session, start, project, profile, thread_id, snapshot['session_id'], bot['id']))
        row = ledger.prepare(conn, session=session, project=project, profile=profile, kind=kind, thread_id=thread_id,
            task_id=bound_task, job_id=job_id, event_floor=floor, source='', python=json.dumps(command), home=home,
            workdir=workdir, session_id=snapshot['session_id'], profile_id=description['profile_id'], started_at=start,
            parent_id=topic['turn_parent_id'] if topic else None, round_no=topic['round'] if topic else None,
            prompt_hash=prompt_hash, relay_message_ids=[m['message_id'] for m in relay_inputs or ()],
            injected_ids=injected_ids, outbox=submission.stage(description, grant, signal, isinstance(client, RelayLease)))
        _publish(row)
        browser_resources.register(conn, {}, project=project, profile=profile, session=session,
                                   started_at=start, thread_id=thread_id, task_id=bound_task,
                                   session_context=hermes_session_auth.context(grant))
        conn.commit()
        if ledger.read(conn, row['execution_id'])['cancel_reason']:
            raise GatewayRefusal('cancelled_before_submit')
        attempted = True
        with startup.phase(profile, project, session, 'submit'):
            receipt = submission.submit(client, conn, row, signal)
        row = ledger.apply_receipt(conn, row['execution_id'], receipt)
        # 同一 submission 的确认回执：receipt 已被网关受理（queued/started/终态）才算
        # admitted；unknown 等未确认状态不算（manager node1977 ②——不确定期间不得
        # 把离线点名标 submitted，保留核对依据）。
        admitted = row['state'] in ('running', 'submitting', 'terminal')
        _start_worker(row['execution_id'])
        return {'ok': True, 'channel': 'hermes-gateway', 'detail': 'admission ' + receipt['admission_id'],
                'submission_id': row['submission_id'], 'admitted': admitted,
                'injected_message_ids': injected_ids}
    except Exception as exc:
        if row is None:
            raise
        if attempted and not submission.refused_before_admission(exc):
            if submission.permanent(exc):
                submission.hold(conn, row['execution_id'], exc.reason)
            else:
                ledger.uncertain(conn, row['execution_id'], type(exc).__name__)
        else:
            ledger.not_submitted(conn, row['execution_id'], str(exc))
        _start_worker(row['execution_id'])
        return {'ok': True, 'channel': 'hermes-gateway', 'detail': 'execution pending reconciliation',
                'submission_id': row['submission_id'], 'admitted': False,
                'injected_message_ids': injected_ids}
    finally:
        conn.close()
        if client:
            client.close()
        session_lock.release()


def _notify_exit(row, code):
    from . import wake
    if row['cancel_reason'] in ('user', 'shutdown', 'superseded'):
        return
    if code:
        wake._report_execution_error(row['profile'], row['project'], row['thread_id'], row['session'],
            row['execution_id'], 'Hermes gateway execution failed: ' + (row['detail'] or row['outcome']),
            exit_code=code, job_id=row['job_id'])
    wake._handle_task_exit(row['profile'], row['project'], row['kind'], row['session'], row['started_at'],
        row['ended_at'], code, row['event_floor'], task_id=row['task_id'], job_id=row['job_id'],
        error=row['detail'] or row['outcome'])


def _finish(conn, row, client):
    from . import wake, browser_resources, heartbeat, events, steer_ledger, hermes_delegations
    cleanup_detail = ''
    if client is not None:
        from . import hermes_gateway_steer
        hermes_gateway_steer.observe_session(conn, client, row['session_id'], row['started_at'])
        if row['cancel_reason'] == 'user' and row['kind'] == 'work' and row['outcome'] != 'not_submitted':
            snapshot = sessions.attach(client, row['session_id'])
            if snapshot.get('running') or snapshot.get('pending'):
                raise GatewayRefusal('session_busy')
            target = row['rewind_target']
            if target is None:
                target = next((message['row_id'] for message in reversed(snapshot['messages'])
                               if message.get('role') == 'user' and type(message.get('row_id')) is int
                               and isinstance(message.get('timestamp'), (int, float))
                               and message['timestamp'] >= row['started_at']
                               and not message.get('archived')), None)
                if target is not None:
                    conn.execute('UPDATE hermes_executions SET rewind_target=? WHERE execution_id=?',
                                 (target, row['execution_id']))
                    conn.commit()
            if target is not None:
                try:
                    sessions.mutate(client, snapshot, 'rewind', {'target_message_id': target},
                                    request_id='stop-' + row['execution_id'])
                except GatewayRefusal as exc:
                    if not exc.compacted_target:
                        raise
                    # Compaction retained the turn in its summary. Keep both the
                    # transcript and its accepted rule hash when rewind is refused.
                    cleanup_detail = 'rewind_target_compacted; transcript preserved'
                else:
                    prompt_state.withdraw(conn, row['execution_id'], 'rewound')
                    conn.commit()
    elif row['outcome'] != 'not_submitted':
        return False
    if client is not None and row['outcome'] == 'failed' and not row['detail']:
        receipt = client.rpc('prompt.receipt', session_id=row['session_id'], admission_id=row['admission_id'],
                             include_result=True, timeout=10)
        if isinstance(receipt, dict):
            row = ledger.apply_receipt(conn, row['execution_id'], receipt)
    code = 0 if row['outcome'] == 'completed' else 1
    from . import hermes_task_recovery
    cue = hermes_task_recovery.active_cue(conn, row)
    unaccepted = cue is not None and cue['state'] == 'unaccepted'
    recovery = code and not unaccepted and startup.eligible(conn, row)
    conn.execute('UPDATE wake_runs SET ended_at=?,exit_code=? WHERE session=? AND started_at=?',
                 (row['ended_at'], code, row['session'], row['started_at']))
    conn.commit()
    if not recovery and not unaccepted:
        _notify_exit(row, code)
    browser_resources.finish_run(row['session'], row['started_at'])
    steer_ledger.reconcile_targets(conn)
    ledger.finish_cleanup(conn, row['execution_id'], detail=cleanup_detail or (row['detail'] if code else ''))
    run = conn.execute('SELECT pid FROM wake_runs WHERE session=? AND started_at=?',
                       (row['session'], row['started_at'])).fetchone()
    retried = False
    with wake._session_lock:
        stopped = row['session'] in wake._intentional_stops
        wake._running_sessions.discard(row['session'])
        wake._running_wakes.pop(row['session'], None)
        if recovery:
            heartbeat.on_exit(row['profile'], pid=(run['pid'] or 0) if run else 0,
                              thread_id=row['thread_id'], advance=False)
            retried = startup.requeue(conn, row)
        wake._intentional_stops.discard(row['session'])
    events.bus.publish('wake.finished', {'session': row['session'], 'wake_started_at': row['started_at'], 'ended_at': row['ended_at']})
    if unaccepted and cue['notice_message_id'] is not None:
        hermes_task_recovery.publish_notice(row['project'], (cue['notice_message_id'], False))
    advance = (row['cancel_reason'] != 'superseded' and hermes_delegations.owned(conn, row)
               and startup.same_turn(conn, row))
    if not recovery:
        heartbeat.on_exit(row['profile'], pid=(run['pid'] or 0) if run else 0,
                          thread_id=row['thread_id'], advance=advance)
    elif not retried and not stopped:
        _notify_exit(row, code)
        if advance and not wake._shutting_down.is_set():
            heartbeat._advance_turn_on_exit(row['profile'], row['thread_id'])
    return True


def _record_uncertain(conn, execution_id, detail):
    """Retry the local state transition without replaying the gateway operation."""
    from . import wake
    delay = 0.25
    while not wake._shutting_down.is_set():
        try:
            ledger.uncertain(conn, execution_id, detail)
            return True
        except sqlite3.OperationalError as exc:
            if not db.is_lock_error(exc):
                raise
            conn.rollback()
            time.sleep(delay)
            delay = min(delay * 2, 3)
    return False


def _watch(execution_id, *, retry_manual=False):
    from . import hermes_delegations, hermes_task_recovery, wake
    client = None
    recovery_started_at = time.monotonic()
    leaving_recovery_probe = False
    failures = 0
    conn = db.get_connection()
    try:
        while True:
            if wake._shutting_down.is_set():
                if client:
                    client.close()
                    client = None
                time.sleep(0.1)
                continue
            row = ledger.read(conn, execution_id)
            if (row['state'] != 'terminal' and (row['cancel_reason'] or not row['admission_id'])
                    and time.time() >= row['reconcile_deadline']):
                detail = row['detail'] or 'Admission confirmation deadline exceeded'
                if not _record_uncertain(conn, execution_id, detail):
                    continue
                row = ledger.read(conn, execution_id)
            _sync_run_state(row)
            if row['state'] in ('manual', 'waiting_delegation') and not row['cancel_reason']:
                cue = hermes_task_recovery.pending(conn, row)
                if cue is not None:
                    try:
                        if client is None:
                            client, _, _ = connection(row['profile'], home=row['home'],
                                                      command=json.loads(row['python']))
                        if hermes_delegations.poll(conn, row, client, task_cue=cue):
                            _sync_delegation_state(conn, ledger.read(conn, execution_id))
                            continue
                        pending = hermes_task_recovery.pending(conn, row)
                        if pending is not None and pending['request_id'] == cue['request_id']:
                            now = time.time()
                            if (pending['next_check_at'] <= now + hermes_task_recovery.START_CHECK_INTERVAL
                                    and time.monotonic() - recovery_started_at < 3):
                                time.sleep(max(0, pending['next_check_at'] - now))
                                continue  # Observe a quick native start without waiting for the next scan.
                    except Exception:
                        logger.exception('Hermes task recovery probe failed execution=%s', execution_id)
                    leaving_recovery_probe = True
                    return  # Retain the durable input and the queued wake for the next check.
            inspect_wait = (not row['cancel_reason'] and row['state'] in ('manual', 'waiting_delegation', 'unknown')
                            and (row['state'] == 'manual' or (row['execution_deadline'] or 0) <= time.time())
                            and hermes_delegations.waiting(conn, row)
                            and hermes_delegations.owned(conn, row)
                            and hermes_delegations.background_kind(conn, row) in ('process', 'mixed'))
            if row['state'] == 'manual' and not retry_manual and not inspect_wait:
                leaving_recovery_probe = True
                return
            manual_attempt = retry_manual and row['state'] == 'manual'
            retry_manual = False
            if row['state'] == 'terminal':
                if not row['cleanup_pending'] or (row['retry_count'] or 0) >= ledger.CLEANUP_MAX_ATTEMPTS:
                    return
                now = time.time()
                if row['cleanup_deadline'] and now >= row['cleanup_deadline']:
                    ledger.mark_cleanup_failed(conn, execution_id, 'cleanup deadline exceeded')
                    return
                delay = (row['next_retry_at'] or 0) - now
                if delay > 0:
                    time.sleep(min(delay, max(0, row['cleanup_deadline'] - now))
                               if row['cleanup_deadline'] else delay)
                    if wake._shutting_down.is_set() or (row['cleanup_deadline']
                            and time.time() >= row['cleanup_deadline']):
                        continue
            seen = submission.version(row['profile'])
            try:
                if row['state'] == 'terminal' and row['outcome'] == 'not_submitted':
                    if _finish(conn, row, None):
                        return
                snapshot = None
                if client is None:
                    client, _, _ = connection(row['profile'], home=row['home'], command=json.loads(row['python']))
                    if wake._shutting_down.is_set():
                        continue
                    snapshot = sessions.attach(client, row['session_id'], omit_messages=True)
                if row['state'] == 'terminal':
                    if _finish(conn, row, client):
                        return
                    time.sleep(1)
                    continue
                if inspect_wait:
                    if hermes_delegations.recover_process_wait(conn, row, client):
                        continue
                    if row['state'] != 'manual':
                        _record_uncertain(conn, execution_id, 'Background process completion unconfirmed')
                    return
                if (hermes_delegations.waiting(conn, row) or
                        (hermes_delegations.cycle(conn, row) and
                         (row['cancel_reason'] or (not hermes_delegations.owned(conn, row)
                          and not hermes_task_recovery.current_admission(conn, row))))):
                    changed = hermes_delegations.poll(conn, row, client)
                    row = ledger.read(conn, execution_id)
                    _sync_delegation_state(conn, row)
                    if not changed:
                        time.sleep(1)
                    continue
                if row['execution_deadline'] and time.time() >= row['execution_deadline'] and not row['cancel_reason']:
                    ledger.cancel(conn, execution_id, 'timeout')
                if not row['admission_id']:
                    if snapshot is None:
                        snapshot = sessions.attach(client, row['session_id'], omit_messages=True)
                    submission.recover(client, conn, ledger.read(conn, execution_id), snapshot,
                                       remote=isinstance(client, RelayLease))
                row = ledger.reconcile(client, conn, execution_id, retry_manual=manual_attempt)
                if row['admission_id'] and row['state'] != 'unknown':
                    failures = 0
                _sync_run_state(row)
                _sync_delegation_state(conn, row)
                if row['state'] == 'manual':
                    logger.error('Hermes execution %s entered manual; automatic reconciliation stopped', execution_id)
                    return
                if row['state'] == 'unknown':
                    failures += 1
                    submission.wait(row, seen, failures, isinstance(client, RelayLease))
                    continue
                from . import hermes_approvals
                hermes_approvals.sync(conn, row, client)
                from . import hermes_gateway_steer
                hermes_gateway_steer.observe_session(conn, client, row['session_id'], row['started_at'])
                if row['state'] == 'terminal':
                    continue
            except Exception as exc:
                from . import wake
                if wake._shutting_down.is_set():
                    # Keep the durable state and pause until shutdown completes or reopens.
                    if client:
                        client.close()
                        client = None
                    continue
                detail = exc.reason if isinstance(exc, GatewayRefusal) else type(exc).__name__
                if row['state'] == 'terminal':
                    # Persisted cleanup deadlines bound retries across engine restarts.
                    if row['cleanup_deadline'] and time.time() >= row['cleanup_deadline']:
                        ledger.mark_cleanup_failed(conn, execution_id, detail + '; cleanup deadline exceeded')
                        logger.error('Hermes cleanup deadline exceeded for execution %s; '
                                     'manual retry required: %s', execution_id, detail)
                        return
                    if isinstance(exc, RelayOffline) and row['cleanup_deadline']:
                        failures += 1
                        submission.wait(row, seen, failures, True)
                        continue
                    if detail == 'session_busy' and row['cleanup_deadline']:
                        # Native cancellation may acknowledge the admission before
                        # its runner becomes idle. The absolute deadline bounds polling.
                        conn.execute('UPDATE hermes_executions SET next_retry_at=?,detail=? WHERE execution_id=?',
                                     (min(time.time() + 3, row['cleanup_deadline']), 'waiting_for_idle', execution_id))
                        conn.commit()
                        continue
                    attempts = ledger.register_cleanup_retry(conn, execution_id, detail)
                    if attempts >= ledger.CLEANUP_MAX_ATTEMPTS:
                        ledger.mark_cleanup_failed(conn, execution_id, detail)
                        logger.error('Hermes cleanup failed for execution %s after %d attempts; '
                                     'manual retry required: %s', execution_id, attempts, detail)
                        return
                    if client:
                        client.close()
                        client = None
                    continue
                if submission.permanent(exc):
                    submission.hold(conn, execution_id, detail)
                elif not _record_uncertain(conn, execution_id, detail):
                    continue
                row = ledger.read(conn, execution_id)
                _sync_run_state(row)
                if row['state'] == 'manual':
                    return
                remote = isinstance(client, RelayLease) or isinstance(exc, RelayOffline)
                if client:
                    client.close()
                    client = None
                failures += 1
                submission.wait(row, seen, failures, remote)
                continue
            time.sleep(3)
    finally:
        if client:
            client.close()
        with _lock:
            _workers.discard(execution_id)
            retry_stop = execution_id in _manual_retries
            _manual_retries.discard(execution_id)
        try:
            if retry_stop and not wake._shutting_down.is_set():
                _start_worker(execution_id, retry_manual=True)
            if leaving_recovery_probe and not wake._shutting_down.is_set():
                # HTTP can adopt while this worker is leaving. Check after unregistering.
                current = ledger.read(conn, execution_id)
                if current is not None and current['state'] == 'running' and hermes_task_recovery.current_admission(conn, current):
                    _start_worker(execution_id)
        finally:
            conn.close()


def _start_worker(execution_id, *, retry_cleanup=False, retry_manual=False):
    with _lock:
        if execution_id in _workers:
            if retry_manual:
                _manual_retries.add(execution_id)
            return
        if retry_cleanup:
            conn = db.get_connection()
            try:
                ledger.retry_cleanup(conn, execution_id)
            finally:
                conn.close()
        _workers.add(execution_id)
    threading.Thread(target=_watch, args=(execution_id,), kwargs={'retry_manual': retry_manual},
                     daemon=True, name='hermes-reconcile').start()


def recover():
    from . import hermes_connections, hermes_delegations
    hermes_connections._POOL.start()
    conn = db.get_connection()
    try:
        for row in ledger.active(conn):
            if hermes_delegations.waiting(conn, row):
                _sync_delegation_state(conn, row)
            else:
                _publish(row)
            _start_worker(row['execution_id'])
        # terminal 后未清理的行重启清理 worker（不 _publish：已终态不再发 spawned）。
        # 已耗尽（cleanup_failed）的行不自动重试，只续剩余额度（设计 6.3 / D2）。
        for row in ledger.cleanup_pending(conn):
            # Expired cleanup work remains failed until an explicit retry.
            if row['cleanup_deadline'] and time.time() >= row['cleanup_deadline']:
                ledger.mark_cleanup_failed(conn, row['execution_id'], 'cleanup deadline exceeded')
                continue
            if (row['retry_count'] or 0) < ledger.CLEANUP_MAX_ATTEMPTS:
                _start_worker(row['execution_id'])
    finally:
        conn.close()


def managed_runs() -> set[tuple[str, float]]:
    """Exact execution identities, including durable terminal cleanup work."""
    conn = db.get_connection()
    try:
        return {(row['session'], row['started_at']) for row in conn.execute(
            'SELECT session,started_at FROM hermes_executions')}
    finally:
        conn.close()


def close_connections(timeout: float = 5.0) -> None:
    """引擎重启本地收尾：集中、有界地关闭所有 viewer 连接（不取消远端执行、不终止 bot）。"""
    from .hermes_gateway_client import close_all
    close_all(timeout)


def cancel(session, *, reason='user', timeout=30):
    state = process_state(session)
    if state is False:
        return None
    if state == []:
        return True
    conn = db.get_connection()
    try:
        rows = ledger.active(conn, session)
        if not rows:
            # 无执行占用：terminal 后可能只剩清理待办（会话禁用但不算 active）。
            pending = ledger.cleanup_pending(conn, session)
            if not pending:
                return None
            for row in pending:
                exhausted = ((row['retry_count'] or 0) >= ledger.CLEANUP_MAX_ATTEMPTS
                             or row['cleanup_deadline'] and time.time() >= row['cleanup_deadline'])
                if exhausted and reason == 'user':
                    _start_worker(row['execution_id'], retry_cleanup=True)
                elif not exhausted:
                    _start_worker(row['execution_id'])
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if not ledger.cleanup_pending(conn, session):
                    return True
                time.sleep(0.1)
            return False
        for row in rows:
            row = ledger.cancel(conn, row['execution_id'], reason)
            submission.notify(row['profile'])
            _sync_run_state(row)
            _start_worker(row['execution_id'], retry_manual=reason == 'user' and row['state'] == 'manual')
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not ledger.active(conn, session):
                return True
            time.sleep(0.1)
        return False
    finally:
        conn.close()
