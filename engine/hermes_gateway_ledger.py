"""Durable admission identities, cancellation intent and terminal cleanup outbox."""
from __future__ import annotations

import threading
import time
import uuid


SCHEMA = """
CREATE TABLE IF NOT EXISTS hermes_executions (
    execution_id TEXT PRIMARY KEY,
    session TEXT NOT NULL,
    started_at REAL NOT NULL,
    project TEXT NOT NULL,
    profile TEXT NOT NULL,
    kind TEXT NOT NULL,
    thread_id INTEGER,
    parent_id INTEGER,
    round INTEGER,
    task_id INTEGER,
    job_id INTEGER,
    event_floor INTEGER,
    source TEXT NOT NULL,
    python TEXT NOT NULL,
    home TEXT NOT NULL,
    workdir TEXT NOT NULL,
    session_id TEXT NOT NULL,
    profile_id TEXT NOT NULL,
    submission_id TEXT NOT NULL UNIQUE,
    admission_id TEXT,
    generation INTEGER,
    authority_epoch INTEGER,
    signing_generation INTEGER,
    state TEXT NOT NULL DEFAULT 'submitting',
    cancel_reason TEXT,
    submit_deadline REAL NOT NULL,
    cancel_deadline REAL,
    reconcile_deadline REAL NOT NULL,
    execution_deadline REAL,
    uncertain_since REAL,
    outcome TEXT,
    ended_at REAL,
    cleanup_pending INTEGER NOT NULL DEFAULT 0,
    retry_count INTEGER NOT NULL DEFAULT 0,
    next_retry_at REAL,
    cleanup_deadline REAL,
    rewind_target INTEGER,
    detail TEXT NOT NULL DEFAULT '',
    UNIQUE(session, started_at)
);
CREATE UNIQUE INDEX IF NOT EXISTS hermes_execution_active
ON hermes_executions(session) WHERE state != 'terminal';
CREATE TABLE IF NOT EXISTS hermes_pending_submissions (
    execution_id TEXT PRIMARY KEY REFERENCES hermes_executions(execution_id) ON DELETE CASCADE,
    instance_id TEXT NOT NULL,
    bot_id INTEGER NOT NULL,
    binding_generation INTEGER NOT NULL,
    remote INTEGER NOT NULL,
    prompt TEXT NOT NULL,
    retries INTEGER NOT NULL DEFAULT 0
);
CREATE TRIGGER IF NOT EXISTS hermes_submission_discard
AFTER UPDATE OF admission_id,state,cancel_reason ON hermes_executions
WHEN NEW.admission_id IS NOT NULL OR NEW.cancel_reason IS NOT NULL OR NEW.state IN ('terminal','manual')
BEGIN
    DELETE FROM hermes_pending_submissions WHERE execution_id=NEW.execution_id;
END;
CREATE TABLE IF NOT EXISTS hermes_session_migrations (
    profile TEXT NOT NULL, old_session_id TEXT NOT NULL, new_session_id TEXT NOT NULL,
    created_at REAL NOT NULL, PRIMARY KEY(profile, old_session_id)
);
"""


def initialize(conn):
    from . import hermes_prompt_state, hermes_delegations
    conn.executescript(SCHEMA)
    conn.executescript(hermes_prompt_state.SCHEMA)
    conn.executescript(hermes_delegations.SCHEMA)


def prepare(conn, *, session, project, profile, kind, thread_id, task_id, job_id,
            event_floor, source, python, home, workdir, session_id, profile_id,
            started_at=None, parent_id=None, round_no=None, prompt_hash=None, relay_message_ids=(),
            outbox=None, injected_ids=()):
    """Commit the write-ahead identity before prompt.submit can reach the wire."""
    start = time.time() if started_at is None else started_at
    eid, submission = uuid.uuid4().hex, uuid.uuid4().hex
    conn.execute('INSERT INTO hermes_executions '
        '(execution_id,session,started_at,project,profile,kind,thread_id,task_id,job_id,event_floor,'
        'source,python,home,workdir,session_id,profile_id,submission_id,submit_deadline,'
        'reconcile_deadline,execution_deadline) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (eid, session, start, project, profile, kind, thread_id, task_id, job_id, event_floor,
         str(source), str(python), str(home), str(workdir), session_id, profile_id, submission,
         start + 30, start + 150, start + 3600 if task_id is not None else None))
    from . import auth
    conn.execute('UPDATE hermes_executions SET parent_id=?,round=?,signing_generation=? WHERE execution_id=?',
                 (parent_id, round_no, auth.signing_keys()[0], eid))
    from . import hermes_prompt_state
    if relay_message_ids:
        conn.executemany("UPDATE inbox SET relay_execution_id=? WHERE message_id=? AND profile=? AND status='pending'",
                         ((eid, mid, profile) for mid in relay_message_ids))
    hermes_prompt_state.stage(conn, eid, str(profile_id), str(session_id), prompt_hash)
    if outbox is not None:
        conn.execute('INSERT INTO hermes_pending_submissions '
                     '(execution_id,instance_id,bot_id,binding_generation,remote,prompt) VALUES(?,?,?,?,?,?)',
                     (eid, *outbox))
    if injected_ids:
        from . import relay
        relay.attach_submission(conn, message_ids=injected_ids, member=profile, submission_id=submission)
    conn.commit()
    return read(conn, eid)


def read(conn, execution_id):
    return conn.execute('SELECT * FROM hermes_executions WHERE execution_id=?', (execution_id,)).fetchone()


CLEANUP_MAX_ATTEMPTS = 5
CLEANUP_BUDGET_SECONDS = 300.0
# 退避序列只覆盖前 4 次失败（第 5 次失败即 mark_cleanup_failed 不再 sleep），
# 故不设第 5 档 16s（reviewer #255 次要③）。
_CLEANUP_BACKOFF = (1.0, 2.0, 4.0, 8.0)


def active(conn, session=None):
    """执行占用：只看 state != terminal；cleanup_pending 不算占用（设计 4.1）。"""
    query = "SELECT * FROM hermes_executions WHERE state != 'terminal'"
    return conn.execute(query + (' AND session=?' if session else ''), (session,) if session else ()).fetchall()


def cleanup_pending(conn, session=None):
    """清理待办：terminal 后尚未完成本地清理的行（会话禁用与清理 worker 重启用）。"""
    query = "SELECT * FROM hermes_executions WHERE state='terminal' AND cleanup_pending=1"
    return conn.execute(query + (' AND session=?' if session else ''), (session,) if session else ()).fetchall()


def _cleanup_backoff(retry_count):
    idx = min(retry_count, len(_CLEANUP_BACKOFF) - 1)
    return _CLEANUP_BACKOFF[idx]


_DISPATCH_LOCKS = [threading.RLock() for _ in range(64)]


def dispatch_lock(execution_id):
    return _DISPATCH_LOCKS[hash(execution_id) % len(_DISPATCH_LOCKS)]


def cancel(conn, execution_id, reason='user', *, now=None):
    """Cancellation retries keep the first intent and absolute deadlines."""
    now = time.time() if now is None else now
    with dispatch_lock(execution_id):
        conn.execute("UPDATE hermes_executions SET cancel_reason=COALESCE(cancel_reason,?), "
                     "cancel_deadline=COALESCE(cancel_deadline,?), "
                     "reconcile_deadline=CASE WHEN cancel_deadline IS NULL THEN ? ELSE reconcile_deadline END, "
                     "state=CASE WHEN state='manual' THEN state ELSE 'cancelling' END "
                     "WHERE execution_id=? AND state!='terminal'",
                     (reason, now + 30, now + 150, execution_id))
        conn.commit()
    return read(conn, execution_id)


# Untimed turns have no execution deadline. Limit a continuous loss of
# status, never the duration of a healthy turn.
UNKNOWN_BUDGET = 300


def uncertain(conn, execution_id, detail, *, now=None):
    now = time.time() if now is None else now
    conn.execute("UPDATE hermes_executions SET state=CASE "
                 "WHEN (CASE WHEN cancel_reason IS NOT NULL OR admission_id IS NULL "
                 "THEN reconcile_deadline ELSE COALESCE(execution_deadline, uncertain_since+?) END)<=? "
                 "OR state='manual' THEN 'manual' ELSE 'unknown' END,"
                 "uncertain_since=COALESCE(uncertain_since,?),detail=? "
                 "WHERE execution_id=? AND state!='terminal'",
                 (UNKNOWN_BUDGET, now, now, detail, execution_id))
    conn.commit()


def record_terminal(conn, row, receipt, now):
    """Record a validated native terminal receipt inside the caller's transaction."""
    if not isinstance(receipt.get('outcome'), str) or not receipt['outcome']:
        raise ValueError('Terminal receipt has no outcome')
    from .hermes_startup import failure_detail
    detail = failure_detail(conn, row, receipt)
    conn.execute("UPDATE hermes_executions SET admission_id=?,generation=?,authority_epoch=?,"
                 "state='terminal',outcome=?,ended_at=?,cleanup_pending=1,cleanup_deadline=?,detail=? "
                 "WHERE execution_id=?",
                 (receipt['admission_id'], receipt.get('execution_generation'), receipt['authority_epoch'],
                  receipt['outcome'], now, now + CLEANUP_BUDGET_SECONDS, detail, row['execution_id']))


def apply_receipt(conn, execution_id, receipt, *, now=None, completed_processes=()):
    """Only the matching admission's authoritative terminal receipt releases it."""
    now = time.time() if now is None else now
    conn.execute('BEGIN IMMEDIATE')
    try:
        row = read(conn, execution_id)
        ref = receipt.get('ref') or {}
        aid, status = receipt.get('admission_id'), receipt.get('status')
        if (row is None or ref.get('session_id') != row['session_id']
                or ref.get('profile_id') != row['profile_id'] or not isinstance(aid, str) or not aid
                or row['admission_id'] is not None and aid != row['admission_id']
                or status not in ('queued', 'started', 'unknown', 'terminal')):
            raise ValueError('Receipt identity or state mismatch')
        if row['state'] == 'terminal':
            if (status == 'terminal' and receipt.get('outcome') == row['outcome'] and not row['detail']
                    and receipt.get('execution_generation') == row['generation']
                    and type(receipt.get('authority_epoch')) is int
                    and receipt['authority_epoch'] >= row['authority_epoch']):
                from .hermes_startup import failure_detail
                detail = failure_detail(conn, row, receipt)
                if detail:
                    conn.execute('UPDATE hermes_executions SET detail=? WHERE execution_id=?', (detail, execution_id))
            conn.commit()
            return read(conn, execution_id)
        gen, epoch = receipt.get('execution_generation'), receipt.get('authority_epoch')
        if gen is not None and type(gen) is not int or type(epoch) is not int:
            raise ValueError('Receipt generation or epoch invalid')
        if row['generation'] is not None and gen is not None and gen < row['generation']:
            raise ValueError('Stale receipt generation')
        if row['authority_epoch'] is not None and epoch < row['authority_epoch']:
            raise ValueError('Stale receipt epoch')
        from . import hermes_task_recovery
        mid = None
        recovery = hermes_task_recovery.active_cue(conn, row)
        recovered_input = recovery is not None
        if status == 'terminal':
            if not isinstance(receipt.get('outcome'), str) or not receipt['outcome']:
                raise ValueError('Terminal receipt has no outcome')
            from . import hermes_delegations
            if completed_processes:
                if row['cancel_reason'] or not hermes_delegations.owned(conn, row) or not hermes_delegations.waiting(conn, row):
                    conn.commit()
                    return row
                conn.executemany('UPDATE hermes_delegations SET consumed=1 WHERE execution_id=? AND delegation_id=?',
                                 [(execution_id, key) for key in completed_processes])
            # A native receipt alone does not acknowledge the task wake.
            if recovery is not None and recovery['state'] == 'started':
                mid = hermes_task_recovery.mark_unaccepted(conn, row, recovery)
            # Settle a recovered turn without holding the task for unrelated callbacks.
            can_wait = not recovered_input or (recovery['state'] == 'accepted' and hermes_delegations.owned(conn, row))
            if can_wait and hermes_delegations.capture(conn, row, receipt):
                conn.execute("UPDATE hermes_executions SET admission_id=?,generation=?,authority_epoch=?,"
                             "state='waiting_delegation',outcome=NULL,ended_at=NULL,cleanup_pending=0,"
                             "execution_deadline=?,detail='' WHERE execution_id=?",
                             (aid, gen, epoch, now + 3600, execution_id))
            else:
                record_terminal(conn, row, receipt, now)
        else:
            state = 'running' if status == 'started' else 'submitting' if status == 'queued' else 'unknown'
            deadline = (row['reconcile_deadline'] if row['cancel_reason'] or row['admission_id'] is None
                        else row['execution_deadline'])
            since = (row['uncertain_since'] or now) if status == 'unknown' else None
            if since is not None and deadline is None:
                deadline = since + UNKNOWN_BUDGET
            if row['state'] == 'manual' or (status == 'unknown' or row['cancel_reason']) and deadline and now >= deadline:
                state = 'manual'
            elif row['cancel_reason']:
                state = 'cancelling'
            conn.execute('UPDATE hermes_executions SET admission_id=?,generation=?,authority_epoch=?,'
                         'state=?,uncertain_since=? WHERE execution_id=?', (aid, gen, epoch, state, since, execution_id))
        # A recovery task input did not carry the old submission's rules or mentions.
        if status in ('queued', 'started', 'terminal') and not recovered_input:
            from . import hermes_prompt_state
            if status == 'terminal' and receipt['outcome'] == 'cancelled' and gen is None and row['generation'] is None:
                hermes_prompt_state.withdraw(conn, execution_id, 'cancelled')
            else:
                hermes_prompt_state.accepted(conn, execution_id)
            # req#168：权威回执受理——把该 submission 关联的 offline_waiting
            # 点名标 submitted（恢复回执补记入口，manager node1981 ①）。同一
            # submission 的点名行在投递未决时已持久关联 submission_id。
            # relay 为可选扩展：仅建 ledger schema 的隔离夹具无 relay 表，
            # 表缺失时跳过（本机/无 relay 环境无点名可结算）。
            from . import relay
            if conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' "
                    "AND name='relay_offline_mentions'").fetchone():
                relay.settle_by_submission(conn, member=row['profile'],
                                           submission_id=row['submission_id'])
        conn.commit()
        hermes_task_recovery.publish_notice(row['project'], mid)
        if read(conn, execution_id)['state'] == 'terminal':
            from . import signing_keys
            signing_keys.retire(conn)
        return read(conn, execution_id)
    except BaseException:
        conn.rollback()
        raise


def retry_cleanup(conn, execution_id, *, now=None):
    """Explicit operator retry renews only an exhausted terminal cleanup budget."""
    now = time.time() if now is None else now
    conn.execute("UPDATE hermes_executions SET retry_count=0,next_retry_at=NULL,cleanup_deadline=?,detail='' "
                 "WHERE execution_id=? AND state='terminal' AND cleanup_pending=1 "
                 "AND (retry_count>=? OR cleanup_deadline<=?)",
                 (now + CLEANUP_BUDGET_SECONDS, execution_id, CLEANUP_MAX_ATTEMPTS, now))
    conn.commit()


def finish_cleanup(conn, execution_id, *, detail=''):
    conn.execute("UPDATE hermes_executions SET cleanup_pending=0,retry_count=0,"
                 "next_retry_at=NULL,cleanup_deadline=NULL,detail=? "
                 "WHERE execution_id=? AND state='terminal'", (detail, execution_id))
    conn.commit()


def register_cleanup_retry(conn, execution_id, detail, *, now=None):
    """登记一次清理失败：retry_count 递增、按退避序列写 next_retry_at、记录原因。

    返回新的 retry_count；retry_count 达到上限即耗尽（由调用方判定 cleanup_failed）。
    计数与 next_retry_at 持久化，重启后只续剩余额度（设计 6.2/6.3）。
    """
    now = time.time() if now is None else now
    row = read(conn, execution_id)
    if row is None or row['state'] != 'terminal':
        return 0
    attempts = (row['retry_count'] or 0) + 1
    conn.execute("UPDATE hermes_executions SET retry_count=?,next_retry_at=?,detail=? "
                 "WHERE execution_id=?", (attempts, now + _cleanup_backoff(attempts - 1), detail, execution_id))
    conn.commit()
    return attempts


def mark_cleanup_failed(conn, execution_id, cause):
    """清理耗尽：保留 cleanup_pending=1 与会话禁用，detail 打 cleanup_failed 标记（设计 6.3）。"""
    row = read(conn, execution_id)
    if row is None or row['state'] != 'terminal':
        return
    conn.execute("UPDATE hermes_executions SET detail=? WHERE execution_id=?",
                 (f'cleanup_failed after {row["retry_count"]} attempts: {cause}', execution_id))
    conn.commit()


def not_submitted(conn, execution_id, detail):
    """Only for a proven pre-dispatch failure or a definitive first-request refusal."""
    with conn:
        changed = conn.execute("UPDATE hermes_executions SET state='terminal',outcome='not_submitted',"
                               "ended_at=?,cleanup_pending=1,detail=? WHERE execution_id=? "
                               "AND admission_id IS NULL AND state!='terminal'",
                               (time.time(), detail, execution_id)).rowcount
        if changed and conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                                    "AND name='relay_offline_mentions'").fetchone():
            conn.execute("UPDATE relay_offline_mentions SET submission_id=NULL WHERE state='offline_waiting' "
                         "AND submission_id=(SELECT submission_id FROM hermes_executions WHERE execution_id=?)",
                         (execution_id,))
    from . import signing_keys
    signing_keys.retire(conn)


def reconcile(client, conn, execution_id, *, now=None, retry_manual=False):
    """Read the pinned admission before cancellation. Submission recovery runs upstream.

    Cancellation RPCs use the smaller of 30 seconds and the remaining cancellation
    budget. Normal receipt polling uses 30 seconds within the execution lifecycle.
    An explicit manual retry permits one pass with a 30-second timeout per RPC,
    preserving the persisted deadlines and manual hold until a terminal receipt.
    """
    now = time.time() if now is None else now
    row = read(conn, execution_id)
    if row['state'] == 'terminal':
        return row
    if not retry_manual and (row['state'] == 'manual' or
            row['cancel_reason'] and now >= row['reconcile_deadline']):
        uncertain(conn, execution_id, row['detail'] or 'Cancellation confirmation deadline exceeded', now=now)
        return read(conn, execution_id)
    if not row['admission_id']:
        uncertain(conn, execution_id, 'Submission receipt unavailable', now=now)
        return read(conn, execution_id)
    if retry_manual:
        rpc_timeout = 30.0
    elif row['cancel_reason']:
        remaining = max(0.0, (row['reconcile_deadline'] or 0) - now)
        rpc_timeout = min(30.0, remaining) if remaining > 0 else 0.0
    else:
        rpc_timeout = 30.0
    receipt = client.rpc('prompt.receipt', session_id=row['session_id'], admission_id=row['admission_id'],
                         timeout=rpc_timeout, include_result=True)
    row = apply_receipt(conn, execution_id, receipt, now=now)
    if row['state'] == 'terminal' or not row['cancel_reason']:
        return row
    if receipt['status'] == 'queued':
        reply = client.rpc('prompt.cancel', session_id=row['session_id'], admission_id=row['admission_id'],
                           timeout=rpc_timeout)
        row = apply_receipt(conn, execution_id, reply, now=now)
    elif receipt['status'] == 'started' and row['generation'] is not None:
        client.rpc('session.interrupt', session_id=row['session_id'],
                   execution_generation=row['generation'], timeout=rpc_timeout)
    elif receipt['status'] == 'unknown' and row['cancel_reason'] == 'user' and row['generation'] is not None:
        # The gateway fences the lost generation and returns its authoritative
        # terminal receipt, preserving any result already captured by the owner.
        reply = client.rpc('prompt.resolve_unknown', session_id=row['session_id'],
                           admission_id=row['admission_id'], execution_generation=row['generation'],
                           timeout=rpc_timeout)
        row = apply_receipt(conn, execution_id, reply, now=now)
    # An interrupt acknowledgement is a session handle, not an admission receipt.
    return row
