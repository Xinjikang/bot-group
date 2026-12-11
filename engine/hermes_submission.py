"""Recover one durable prompt identity across a viewer or relay disconnect."""
from __future__ import annotations

from contextlib import contextmanager
import logging
import threading
import time

from . import hermes_gateway_ledger as ledger
from .hermes_gateway_client import GatewayRefusal, GatewayTransportError, prompt_send_guard

LOG = logging.getLogger(__name__)
MAX_REPLAYS = 4
_BACKOFF = (1, 2, 4, 8, 15)
_ready = threading.Condition()
_versions = {}


def notify(profile):
    with _ready:
        _versions[profile] = _versions.get(profile, 0) + 1
        _ready.notify_all()


def version(profile):
    with _ready:
        return _versions.get(profile, 0)


def wait(row, seen, failures, remote):
    delay = _BACKOFF[min(failures - 1, len(_BACKOFF) - 1)]
    if row['state'] == 'terminal':
        delay = min(delay, max(0, row['cleanup_deadline'] - time.time()))
    elif row['cancel_reason'] or not row['admission_id']:
        delay = min(delay, max(0, row['reconcile_deadline'] - time.time()))
    if remote:
        with _ready:
            _ready.wait_for(lambda: _versions.get(row['profile'], 0) != seen, timeout=delay)
    else:
        time.sleep(delay)


def stage(description, grant, signal, remote):
    instance = description.get('instance_id')
    if not isinstance(instance, str) or not instance:
        return None
    return instance, grant['bot_id'], grant['generation'], int(remote), signal


def refused_before_admission(exc):
    return isinstance(exc, GatewayRefusal) and exc.reason in {
        'invalid_params', 'permission_denied', 'unknown_method', 'not_found', 'unauthorized',
        'cancelled_before_submit'}


def permanent(exc):
    return refused_before_admission(exc) or isinstance(exc, GatewayRefusal) and exc.reason in {
        'admission_conflict', 'recovery_identity_mismatch', 'recovery_ownership_changed',
        'recovery_budget_exhausted', 'recovery_receipt_mismatch', 'capability_denied',
        'authentication_failed', 'forbidden', 'invalid_ticket'}


def hold(conn, execution_id, reason):
    conn.execute("UPDATE hermes_executions SET state='manual',detail=? "
                 "WHERE execution_id=? AND state!='terminal'", (reason, execution_id))
    conn.commit()
    LOG.warning('Gateway reconciliation paused execution=%s reason=%s', execution_id, reason)


def submit(client, conn, row, text, *, retry=False):
    from . import wake

    @contextmanager
    def guard():
        with ledger.dispatch_lock(row['execution_id']):
            current = ledger.read(conn, row['execution_id'])
            if current['cancel_reason'] and not retry:
                raise GatewayRefusal('cancelled_before_submit')
            if (current['cancel_reason'] or current['admission_id']
                    or current['state'] not in ('submitting', 'unknown') or wake._shutting_down.is_set()
                    or (retry and time.time() >= current['reconcile_deadline'])):
                raise GatewayTransportError('Dispatch no longer permitted')
            yield

    token = prompt_send_guard.set(guard)
    try:
        return client.rpc('prompt.submit', session_id=row['session_id'],
                          submission_id=row['submission_id'], text=text)
    finally:
        prompt_send_guard.reset(token)


def _claim(conn, row, pending):
    """Serialize the dispatch decision with stop, revocation and other recovery attempts."""
    from . import hermes_startup, hermes_session_auth, wake
    from fastapi import HTTPException
    with conn:
        conn.execute('BEGIN IMMEDIATE')
        current = ledger.read(conn, row['execution_id'])
        if (current['state'] not in ('submitting', 'unknown') or current['admission_id']
                or current['cancel_reason'] or wake._shutting_down.is_set()):
            return False
        if time.time() >= current['reconcile_deadline'] or pending['retries'] >= MAX_REPLAYS:
            raise GatewayRefusal('recovery_budget_exhausted')
        if not hermes_startup.same_turn(conn, current):
            raise GatewayRefusal('recovery_ownership_changed')
        scope = {k: current[k] for k in ('project', 'profile', 'session', 'session_id', 'thread_id')}
        try:
            scope.update(generation=pending['binding_generation'], signing_generation=current['signing_generation'])
            grant = hermes_session_auth.validate(conn, scope)
        except HTTPException as exc:
            raise GatewayRefusal('recovery_ownership_changed') from exc
        if grant['bot_id'] != pending['bot_id'] or grant['kind'] != current['kind']:
            raise GatewayRefusal('recovery_ownership_changed')
        if current['task_id'] is not None and not conn.execute(
                "SELECT 1 FROM tasks WHERE id=? AND project=? AND claimed_by=? AND status='in_progress'",
                (current['task_id'], current['project'], current['profile'])).fetchone():
            raise GatewayRefusal('recovery_ownership_changed')
        return conn.execute('UPDATE hermes_pending_submissions SET retries=retries+1 '
                            'WHERE execution_id=? AND retries=?',
                            (row['execution_id'], pending['retries'])).rowcount == 1


def _remember(conn, row, receipt):
    # A duplicate submit may already be terminal but lacks the result needed for
    # delegation tracking. Persist its identity before the full receipt read.
    if not isinstance(receipt, dict):
        raise GatewayRefusal('recovery_receipt_mismatch')
    aid = receipt.get('admission_id')
    ref = receipt.get('ref') or {}
    if (not isinstance(ref, dict) or not isinstance(aid, str) or not aid
            or ref.get('session_id') != row['session_id']
            or ref.get('profile_id') != row['profile_id']
            or receipt.get('status') not in ('queued', 'started', 'terminal', 'unknown')
            or type(receipt.get('authority_epoch')) is not int):
        raise GatewayRefusal('recovery_receipt_mismatch')
    with conn:
        conn.execute("UPDATE hermes_executions SET admission_id=?, authority_epoch=?, detail='' "
                     "WHERE execution_id=? AND admission_id IS NULL AND state!='terminal'",
                     (aid, receipt['authority_epoch'], row['execution_id']))


def recover(client, conn, row, snapshot, *, remote):
    """Discover an existing input first. Only a live, fenced outbox may issue a write."""
    eid = row['execution_id']
    if row['admission_id'] or row['state'] == 'terminal':
        return
    if not isinstance(snapshot, dict) or snapshot.get('session_id') != row['session_id']:
        raise GatewayRefusal('recovery_identity_mismatch')
    candidates = snapshot.get('pending')
    if not isinstance(candidates, list) or any(not isinstance(x, dict) for x in candidates):
        raise GatewayRefusal('recovery_receipt_mismatch')
    matches = [x for x in candidates if x.get('input_id') == row['submission_id']]
    if len(matches) > 1:
        raise GatewayRefusal('recovery_receipt_mismatch')
    if matches:
        _remember(conn, row, matches[0])
        return
    pending = conn.execute('SELECT * FROM hermes_pending_submissions WHERE execution_id=?', (eid,)).fetchone()
    if not pending or row['cancel_reason'] or row['state'] == 'manual':
        return
    if row['reconcile_deadline'] <= time.time():
        raise GatewayRefusal('recovery_budget_exhausted')
    if snapshot.get('queue_held') or candidates or snapshot.get('running') is not False:
        # No new input behind another turn or a held queue.
        return
    if pending['retries'] >= MAX_REPLAYS:
        raise GatewayRefusal('recovery_budget_exhausted')
    description = client.rpc('runtime.describe')
    if (not isinstance(description, dict) or description.get('profile_id') != row['profile_id']
            or description.get('instance_id') != pending['instance_id']
            or 'durable-admission-v1' not in description.get('capabilities', ())
            or bool(pending['remote']) != remote):
        raise GatewayRefusal('recovery_identity_mismatch')
    if not _claim(conn, row, pending):
        return
    LOG.info('Gateway recovering submission execution=%s attempt=%d', eid, pending['retries'] + 1)
    receipt = submit(client, conn, row, pending['prompt'], retry=True)
    _remember(conn, row, receipt)
