"""Bounded, shared transcript reads for the remote Hermes reasoning panel."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
import json
import logging
import math
import threading
import time

from . import config, hermes_gateway, reasoning
from .hermes_gateway_client import GatewayRefusal

logger = logging.getLogger(__name__)
_MAX_ACTIVE = 2
_workers = ThreadPoolExecutor(max_workers=_MAX_ACTIVE, thread_name_prefix="relay-history")
_lock = threading.Lock()
_reads = {}
_SUCCESS_TTL = 5
_ERROR_TTL = 20
_IDLE_TTL = 900


@dataclass(frozen=True)
class Snapshot:
    captured: float = 0
    expires: float = 0
    target: str | None = None
    cursor: str | None = None
    since: float = math.inf
    rows: tuple = ()
    legacy: bool = False
    error: str | None = None


def _display_entry(row, since):
    """Keep the UI projection only. Tool result rows carry the original call's arguments."""
    stamp = row.get('timestamp')
    if (row.get('row_kind') != 'message' or type(stamp) not in (float, int)
            or not math.isfinite(stamp) or stamp < since or row.get('role') not in ('assistant', 'tool')):
        return None
    calls, thought, name = [], '', ''
    if row['role'] == 'tool':
        name = row.get('name') or 'tool'
        args = row.get('args')
        preview = (json.dumps(args, ensure_ascii=False) if isinstance(args, dict)
                   else args if isinstance(args, str) else row.get('context') or '')
        calls.append(dict(name=name, args_preview=preview[:reasoning._TOOL_ARGS_PREVIEW]))
    else:
        thought = (row.get('reasoning') or row.get('reasoning_content') or '').strip()
        if not thought:
            return None
    # The execution ledger determines completion and message_executions supplies reply boundaries.
    return dict(role=row['role'], reasoning=thought, tool_calls=calls, tool_name=name,
                timestamp=stamp, reply_message_id=None, finished=False)


def _page(client, target, order, cursor):
    params = dict(session_id=target, order=order, limit=500 if order == 'oldest' else 100,
                  inline_images=False)
    if cursor is not None:
        params['cursor'] = cursor
    page = client.rpc('session.transcript', timeout=config.remote_export_timeout(), **params)
    if (page.get('session_id') != target or not isinstance(page.get('rows'), list)
            or type(page.get('reset')) is not bool or 'next_cursor' not in page):
        raise ValueError('invalid transcript response')
    token = page['next_cursor']
    if not (token is None and order == 'latest') and not (isinstance(token, str) and token):
        raise ValueError('invalid continuation')
    return page


def _transcript(client, target, order, start, previous, stats):
    forward = order == 'oldest'
    cursor = previous.cursor if forward and previous.target == target and previous.since <= start else None
    rows = [r for r in previous.rows if r['timestamp'] >= start] if cursor else []
    seen = set()
    while True:
        try:
            page = _page(client, target, order, cursor)
        except GatewayRefusal as exc:
            if not (cursor and exc.reason == 'invalid_params' and exc.field == 'cursor' and not stats['rebuild']):
                raise
            stats['rebuild'] = True
            rows, cursor = [], None
            seen.clear()
            continue
        batch, token = page['rows'], page['next_cursor']
        if page['reset']:
            rows.clear()
            seen.clear()
            if cursor:
                stats['resets'] += 1
                if stats['resets'] > 1:
                    raise ValueError('unstable transcript')
        if (batch or not forward) and token is not None and not page['reset'] and (token == cursor or token in seen):
            raise ValueError('stalled continuation')
        stats['pages'] += 1
        stats['rows'] += len(batch)
        stats['truncated'] += sum(bool(row.get('truncated')) for row in batch)
        since = start if forward else -math.inf
        entries = [entry for row in batch if (entry := _display_entry(row, since)) is not None]
        if forward:
            rows.extend(entries)
            if not batch:
                return Snapshot(target=target, since=start, rows=tuple(rows), cursor=token)
        else:
            # Each latest page is chronological. A compaction handoff can have a newer timestamp.
            rows[:0] = entries
            times = [r['timestamp'] for r in batch if r.get('row_kind') == 'message'
                     and type(r.get('timestamp')) in (int, float)]
            if token is None or (times and min(times) < start):
                since = -math.inf if token is None else min(times)
                return Snapshot(target=target, since=since, rows=tuple(rows))
        seen.add(token)
        cursor = token


def _legacy(client, target):
    tip = client.rpc('session.resume', session_id=target, omit_messages=True,
                     timeout=config.remote_resume_timeout())['session_id']
    exported = client.rpc('session.export', session_id=tip, format='json',
                          timeout=config.remote_export_timeout())
    return Snapshot(target=target, since=-math.inf, legacy=True,
                    rows=tuple(json.loads(exported['content'])['messages']))


def _fetch(profile, session_id, title, order, start, previous):
    captured, begin = time.time(), time.monotonic()
    stats = dict(calls=0, tx=0, rx=0, pages=0, rows=0, resets=0, truncated=0, rebuild=False)
    mode = 'latest' if order == 'latest' else 'initial'
    status = 'ok'
    try:
        client, _, _ = hermes_gateway.connection(profile, read_only=True, history=True)
        with client:
            client.client.history_stats = stats
            target = session_id
            if not target:
                matches = client.rpc('session.list', title=title, timeout=5)['sessions']
                target = matches[0]['session_id'] if matches else None
            result = Snapshot(since=-math.inf)
            if target:
                if order == 'oldest' and previous.cursor and previous.target == target and previous.since <= start:
                    mode = 'incremental'
                legacy = previous.legacy
                if not legacy:
                    try:
                        result = _transcript(client, target, order, start, previous, stats)
                    except GatewayRefusal as exc:
                        if exc.code != -32601 and exc.reason != 'unknown_method':
                            raise
                        legacy = True
                if legacy:
                    mode = 'legacy'
                    result = _legacy(client, target)
        if mode == 'incremental' and not stats['rows'] and not stats['resets'] and not stats['rebuild']:
            mode = 'empty'
        return replace(result, captured=captured, expires=time.monotonic() + _SUCCESS_TTL)
    except Exception as exc:
        status = type(exc).__name__
        permanent = False
        if isinstance(exc, GatewayRefusal):
            permanent = exc.reason == 'invalid_params' and exc.field != 'cursor'
            # Only emit fixed diagnostic labels. Free-form detail can contain credentials or content.
            detail = exc.diagnostic_detail
            if detail and detail not in ('invalid cursor', 'cursor mismatch', 'must be a boolean'):
                detail = '[redacted]'
            logger.warning('Remote history refused reason=%s field=%s detail=%s', exc.reason, exc.field,
                           detail)
        else:
            logger.warning('Remote history read failed profile=%s error=%s', profile, status)
        return replace(previous, cursor=None if stats['rebuild'] else previous.cursor,
                       expires=time.monotonic() + _ERROR_TTL, error='invalid_params' if permanent else 'retry')
    finally:
        logger.info('Remote history profile=%s mode=%s status=%s start=%.3f end=%.3f elapsed_ms=%d '
                    'calls=%d tx_bytes=%d rx_bytes=%d pages=%d rows=%d resets=%d truncated=%d rebuild=%s',
                    profile, mode, status, captured, time.time(), (time.monotonic() - begin) * 1000,
                    stats['calls'], stats['tx'], stats['rx'], stats['pages'], stats['rows'],
                    stats['resets'], stats['truncated'], stats['rebuild'])


def _entries(snapshot, after_id, started_at, ended_at):
    if snapshot.legacy:
        return reasoning._gateway_entries(snapshot.rows, after_id, started_at, ended_at)
    # Tool rows have no durable row_id. Number visible entries within the same execution
    # in both read directions, independently of page size and upstream cursor encoding.
    visible = (r for r in snapshot.rows if r['timestamp'] >= started_at
               and (ended_at is None or r['timestamp'] < ended_at))
    entries = [dict(row, id=i) for i, row in enumerate(visible, 1) if i > after_id]
    return {'entries': entries, 'latest_id': entries[-1]['id'] if entries else after_id}


def read(profile, generation, session_id, title, after_id, started_at, ended_at, completed_at):
    order = 'latest' if ended_at is not None else 'oldest'
    key = (profile, generation, session_id, None if session_id else title, order)
    with _lock:
        now = time.monotonic()
        for other, future in list(_reads.items()):
            if future.done():
                saved = future.result()
                if saved.expires + _IDLE_TTL <= now:
                    del _reads[other]
                elif other != key and saved.expires <= now and not saved.error and (saved.legacy or other[-1] == 'latest'):
                    # Drop large export bodies and finished windows when the response TTL expires.
                    del _reads[other]
        future = _reads.get(key)
        if future is not None and not future.done():
            return {'retry_after_ms': 1000}
        snap = future.result() if future else Snapshot()
        if snap.error == 'invalid_params':
            return {'history_error': 'invalid_params'}
        if snap.error and snap.expires > now:
            return {'retry_after_ms': max(1000, math.ceil((snap.expires - now) * 1000))}
        # A final read must include events flushed when the execution ended.
        stale = completed_at is not None and snap.captured < completed_at <= time.time()
        if snap.expires <= now or stale or snap.since > started_at:
            if sum(not f.done() for f in _reads.values()) < _MAX_ACTIVE:
                if future is None and len(_reads) >= 8:
                    oldest = min((k for k, f in _reads.items() if f.done()),
                                 key=lambda k: _reads[k].result().expires)
                    del _reads[oldest]
                if snap.legacy or order == 'latest':
                    snap = replace(snap, rows=())
                _reads[key] = _workers.submit(_fetch, profile, session_id, title, order, started_at, snap)
            return {'retry_after_ms': 1000}
    return _entries(snap, after_id, started_at, ended_at)
