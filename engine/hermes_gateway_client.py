"""Hermes public CLI discovery and hermes-gateway-v1 RPC transport.

No Hermes Python modules are loaded. The native control protocol issues a
single-use ticket, which authenticates the official /api/ws endpoint.
"""
from __future__ import annotations

from contextlib import nullcontext
from contextvars import ContextVar
import hashlib
import ipaddress
import json
import logging
import os
from pathlib import Path
import re
import socket
import subprocess
import threading
import time
from urllib.parse import urlsplit

_LOG = logging.getLogger(__name__)
# The lease may wait behind another RPC. Recheck dispatch permission at the
# actual write, without holding a cancellation lock while waiting for a reply.
prompt_send_guard = ContextVar('prompt_send_guard', default=nullcontext)


class GatewayTransportError(RuntimeError):
    """An RPC outcome may be unknown; the caller must reconcile its receipt."""


class GatewayRefusal(RuntimeError):
    def __init__(self, reason, code=None, *, compacted_target=False, field=None, detail=None):
        super().__init__(reason)
        self.reason, self.code = reason, code
        self.compacted_target = compacted_target
        self.field = field if isinstance(field, str) and re.fullmatch(r'[a-zA-Z0-9_.-]{1,80}', field) else None
        # Diagnostic context stays out of exception text and public errors.
        self.diagnostic_detail = None
        if isinstance(detail, str):
            line = ''.join(c if c.isprintable() else ' ' for c in detail[:320])
            self.diagnostic_detail = ' '.join(line.split())[:160]


class GatewayUnavailable(GatewayTransportError):
    """All eligible local control endpoints are absent."""


def remaining(deadline):
    value = deadline - time.monotonic()
    if value <= 0:
        raise GatewayTransportError('Hermes gateway connection deadline exceeded')
    return value


def _pipe_exchange(home, data, timeout):
    import _winapi as win
    import ctypes
    import psutil
    from ctypes import wintypes

    digest = hashlib.sha256(os.path.normcase(str(Path(home).resolve())).encode()).hexdigest()[:16]
    name = rf'\\.\pipe\hermes-gateway-{digest}'
    deadline = time.monotonic() + timeout

    def budget():
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError('Hermes control deadline exceeded')
        return max(1, int(left * 1000))

    def complete(operation):
        try:
            if win.WaitForSingleObject(operation.event, budget()) != win.WAIT_OBJECT_0:
                raise TimeoutError('Hermes control deadline exceeded')
            count, error = operation.GetOverlappedResult(False)
            if error:
                raise OSError(error, 'Hermes control I/O failed')
            return count
        except BaseException:
            operation.cancel()
            operation.GetOverlappedResult(True)
            raise

    while True:
        try:
            # Identification-only impersonation lets the server authenticate the
            # caller without using its token to perform unrelated operations.
            handle = win.CreateFile(name, 0xC0000000, 0, 0, win.OPEN_EXISTING,
                                    win.FILE_FLAG_OVERLAPPED | 0x00110000, 0)
            break
        except OSError as exc:
            if exc.winerror != 231:
                raise
            win.WaitNamedPipe(name, budget())
    try:
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        peer_pid = wintypes.ULONG()
        get_peer = kernel.GetNamedPipeServerProcessId
        get_peer.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)]
        get_peer.restype = wintypes.BOOL
        if not get_peer(handle, ctypes.byref(peer_pid)):
            raise PermissionError('Cannot verify Hermes control peer')
        if psutil.Process(peer_pid.value).username() != psutil.Process().username():
            raise PermissionError('Hermes control peer belongs to another user')
        remaining = data
        while remaining:
            operation, _ = win.WriteFile(handle, remaining, overlapped=True)
            sent = complete(operation)
            if not sent:
                raise ConnectionError('Hermes control closed during request')
            remaining = remaining[sent:]
        response = bytearray()
        while b'\n' not in response:
            operation, _ = win.ReadFile(handle, 4096, overlapped=True)
            count = complete(operation)
            if not count:
                raise ConnectionError('Hermes control closed before response')
            response.extend(operation.getbuffer()[:count])
            if len(response) > 65536:
                raise ValueError('Hermes control response too large')
        return bytes(response).split(b'\n', 1)[0]
    finally:
        win.CloseHandle(handle)


def _socket_exchange(home, data, timeout):
    deadline = time.monotonic() + timeout
    path = Path(home) / 'gateway.sock'
    if not path.exists():
        pointer = Path(home) / 'gateway.sock.path'
        stat = pointer.stat()
        if stat.st_uid != os.getuid() or stat.st_mode & 0o077:
            raise PermissionError('Unsafe Hermes control pointer')
        path = Path(pointer.read_text(encoding='utf-8').strip())
    stat = path.stat()
    if stat.st_uid != os.getuid() or stat.st_mode & 0o077:
        raise PermissionError('Unsafe Hermes control socket')
    with socket.socket(socket.AF_UNIX) as peer:
        peer.settimeout(remaining(deadline))
        peer.connect(str(path))
        peer.settimeout(remaining(deadline))
        peer.sendall(data)
        response = bytearray()
        while b'\n' not in response:
            peer.settimeout(remaining(deadline))
            chunk = peer.recv(4096)
            if not chunk or len(response) + len(chunk) > 65536:
                raise ConnectionError('Invalid Hermes control response')
            response.extend(chunk)
    return bytes(response).split(b'\n', 1)[0]


def ticket(endpoint, *, purpose='interactive', timeout=5):
    request = {'protocol': 1, 'id': 1, 'verb': 'session-ticket', 'params': {
        'profile_id': endpoint['profile_id'], 'instance_id': endpoint['instance_id'], 'purpose': purpose}}
    exchange = _pipe_exchange if os.name == 'nt' else _socket_exchange
    response = json.loads(exchange(endpoint.get('control_home') or endpoint['profile_id'],
                                   json.dumps(request).encode() + b'\n', timeout))
    result = response.get('result') or {}
    if (response.get('ok') is not True or response.get('protocol') != 1 or response.get('id') != 1
            or any(result.get(key) != endpoint[key] for key in ('profile_id', 'instance_id', 'runtime_protocol'))
            or not isinstance(result.get('ticket'), str) or not result['ticket']):
        raise GatewayTransportError('Hermes control identity mismatch')
    return result['ticket']


def discover(home: Path, *, timeout=2):
    """Read an existing owner's control identity, including a serving multiplexer."""
    exchange = _pipe_exchange if os.name == 'nt' else _socket_exchange
    deadline = time.monotonic() + timeout
    homes = [home]
    if home.parent.name == 'profiles':
        homes.append(home.parent.parent)
    for control_home in homes:
        try:
            raw = exchange(control_home, b'{"protocol":1,"verb":"identify","id":1}\n', remaining(deadline))
        except (FileNotFoundError, ConnectionRefusedError):
            continue
        try:
            response = json.loads(raw)
            payload = response['result']
            if (response.get('ok') is not True or response.get('protocol') != 1
                    or response.get('id') != 1 or payload.get('state') != 'ready'):
                raise GatewayTransportError('Hermes gateway is unavailable for reading')
            matches = [p for p in payload['served_profiles']
                       if Path(p['home']).resolve() == home.resolve()]
            if len(matches) != 1 or Path(matches[0]['profile_id']).resolve() != home.resolve():
                raise GatewayTransportError('Hermes gateway profile mismatch')
            endpoint = {key: payload[key] for key in
                        ('instance_id', 'authority_epoch', 'runtime_protocol', 'api_origin')}
            endpoint.update(profile_id=matches[0]['profile_id'], control_home=str(control_home))
            endpoint['code_sha'] = payload.get('code_sha')
            if (not isinstance(endpoint['instance_id'], str) or not endpoint['instance_id']
                    or type(endpoint['authority_epoch']) is not int or endpoint['authority_epoch'] <= 0
                    or 'session-authority-v1' not in payload['capabilities']):
                raise GatewayTransportError('Hermes gateway identity is invalid')
            return _validate_endpoint(endpoint, home)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise GatewayTransportError('Hermes gateway discovery returned invalid data') from exc
    raise GatewayUnavailable('Hermes gateway is not running')


def _validate_endpoint(endpoint, home):
    if Path(endpoint['profile_id']).resolve() != Path(home).resolve() or endpoint['runtime_protocol'] != 1:
        raise GatewayTransportError('Hermes gateway profile or protocol mismatch')
    origin = urlsplit(endpoint['api_origin'])
    if (origin.scheme not in ('http', 'https') or origin.username or origin.password
            or origin.query or origin.fragment or origin.path not in ('', '/')
            or not ipaddress.ip_address(origin.hostname).is_loopback):
        raise GatewayTransportError('Hermes gateway must publish a loopback origin')
    return endpoint


def ensure(command: list[str], home: Path, *, env=None, timeout=60):
    child_env = dict(os.environ if env is None else env)
    child_env['HERMES_HOME'] = str(home)
    started = time.monotonic()
    try:
        result = subprocess.run(command + ['gateway', 'ensure', '--json', '--timeout', str(timeout)],
                                env=child_env, capture_output=True, text=True, encoding='utf-8',
                                timeout=timeout + 10, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired as exc:
        from .execution_errors import redact
        def safe(value):
            if isinstance(value, bytes):
                value = value.decode('utf-8', errors='replace')
            return redact(str(value or '')[-6000:])
        logging.getLogger(__name__).error('Hermes gateway ensure timeout elapsed=%.2fs stdout=%s stderr=%s',
                                         time.monotonic()-started, safe(exc.stdout), safe(exc.stderr))
        raise
    try:
        status = json.loads(result.stdout)
    except ValueError as exc:
        raise GatewayTransportError('Hermes gateway ensure returned invalid JSON') from exc
    if result.returncode or status.get('state') != 'ready' or not isinstance(status.get('endpoint'), dict):
        reason = status.get('reason_code')
        raise GatewayTransportError('Hermes gateway unavailable: ' + (reason if isinstance(reason, str) else 'unknown'))
    endpoint = status['endpoint']
    if status.get('client_code_sha') and endpoint.get('code_sha') != status['client_code_sha']:
        raise GatewayTransportError('Hermes gateway needs restart after installation update')
    return _validate_endpoint(endpoint, home)


# 活跃 viewer 连接 registry：引擎重启本地收尾需要集中、有界地关闭所有连接（设计 6.1 本地连接关闭硬超时 5s）。
_ACTIVE: set['GatewayClient'] = set()
_ACTIVE_LOCK = threading.Lock()
_CLOSING = threading.Event()


def _register(client: 'GatewayClient') -> bool:
    with _ACTIVE_LOCK:
        if _CLOSING.is_set():
            return False
        _ACTIVE.add(client)
        return True


def resume_connections() -> None:
    from . import hermes_connections
    hermes_connections.resume()
    with _ACTIVE_LOCK:
        _CLOSING.clear()


def _unregister(client: 'GatewayClient') -> None:
    with _ACTIVE_LOCK:
        _ACTIVE.discard(client)


def _close_one(client: 'GatewayClient') -> None:
    try:
        client.close()
    except Exception:
        pass


def close_all(timeout: float = 5.0) -> None:
    """Close viewers within one total budget and reject late connections."""
    from . import hermes_connections
    hermes_connections.stop()
    with _ACTIVE_LOCK:
        _CLOSING.set()
        clients = list(_ACTIVE)
    if not clients:
        return
    deadline = time.monotonic() + timeout
    workers = []
    for client in clients:
        worker = threading.Thread(target=_close_one, args=(client,), daemon=True)
        worker.start()
        workers.append(worker)
    for worker in workers:
        worker.join(max(0.0, deadline - time.monotonic()))


class GatewayClient:
    """One viewer connection; the receiver drains events independently of RPCs.

    transport 抽取（req#168）：本地 bot 走本机 websockets 直连；远程 bot 传
    relay transport（引擎↔插件 WSS 的一条流），传输内容仍是现有 JSON-RPC 帧，
    ticket/协议协商由插件在本机完成。不同 transport 的 JSON-RPC id 各自从 1
    开始（每实例独立 _sequence）。
    """
    def __init__(self, endpoint, *, on_event=None, deadline=None, max_message_bytes=8 * 1024 * 1024,
                 transport=None):
        from websockets.sync.client import connect
        if _CLOSING.is_set():
            raise GatewayTransportError('Hermes viewers are closing')
        self.endpoint = endpoint
        if transport is not None:
            # 远程 relay：插件已在本机完成取票与 /api/ws 连接，引擎直接持流。
            self._socket = transport
            self._skip_protocol_check = True
        else:
            origin = endpoint['api_origin'].rstrip('/')
            url = origin.replace('https:', 'wss:', 1).replace('http:', 'ws:', 1) + '/api/ws'
            token = ticket(endpoint, **({'timeout': remaining(deadline)} if deadline else {}))
            self._socket = connect(url, subprotocols=['hermes-gateway-v1', 'hermes-gateway-ticket.' + token],
                                   proxy=None, open_timeout=remaining(deadline) if deadline else 10,
                                   close_timeout=1, ping_interval=20, ping_timeout=5, max_size=max_message_bytes)
            self._skip_protocol_check = False
            if self._socket.subprotocol != 'hermes-gateway-v1':
                self._socket.close()
                raise GatewayTransportError('Hermes gateway protocol mismatch')
        self._condition = threading.Condition()
        self._pending = {}
        self.history_stats = None
        self._sequence = 0
        self._closed = False
        self._read_error = None
        self._on_event = on_event
        if not _register(self):
            self.close()
            raise GatewayTransportError('Hermes viewers are closing')
        threading.Thread(target=self._read, name='hermes-gateway-reader', daemon=True).start()

    def _read(self):
        cause, sent_code, received_code = 'peer_closed', None, None
        try:
            for raw in self._socket:
                frame = json.loads(raw)
                callback = None
                with self._condition:
                    rid = frame.get('id')
                    if rid in self._pending:
                        if self.history_stats is not None:
                            self.history_stats['rx'] += len(raw.encode('utf-8') if isinstance(raw, str) else raw)
                        self._pending[rid] = frame
                        self._condition.notify_all()
                    elif self._on_event is not None:
                        callback = self._on_event
                if callback:
                    callback(frame)
        except Exception as exc:
            close = getattr(exc, 'sent', None)
            received = getattr(exc, 'rcvd', None)
            cause = type(exc).__name__
            sent_code = getattr(close, 'code', None)
            received_code = getattr(received, 'code', None)
            if close is not None and close.code == 1009:
                self._read_error = 'Hermes response exceeds the WebSocket receive limit'
            elif isinstance(exc, GatewayTransportError):
                self._read_error = str(exc)
        finally:
            _unregister(self)
            with self._condition:
                log = _LOG.info if self._closed else _LOG.warning
                log('Hermes WS closed connection=%x cause=%s sent_code=%s received_code=%s pending=%d',
                    id(self), 'local_close' if self._closed else cause,
                    sent_code, received_code, len(self._pending))
                self._closed = True
                self._condition.notify_all()

    def _rpc_failure(self, method, rid, started, cause):
        safe_method = method if isinstance(method, str) and re.fullmatch(r'[a-zA-Z0-9_.]{1,80}', method) else 'invalid'
        _LOG.warning('Hermes RPC failed connection=%x method=%s rpc_id=%d cause=%s elapsed=%.3fs',
                     id(self), safe_method, rid, cause, time.monotonic() - started)

    def rpc(self, method, *, timeout=30, **params):
        from websockets.exceptions import ConnectionClosed
        started = time.monotonic()
        with self._condition:
            if self._closed or _CLOSING.is_set():
                raise GatewayTransportError('Hermes viewer disconnected')
            self._sequence += 1
            rid = self._sequence
            self._pending[rid] = None
            try:
                request = json.dumps({'jsonrpc': '2.0', 'id': rid, 'method': method, 'params': params})
                if method == 'prompt.submit':
                    with prompt_send_guard.get()():
                        self._socket.send(request)
                else:
                    self._socket.send(request)
                if self.history_stats is not None:
                    self.history_stats['calls'] += 1
                    self.history_stats['tx'] += len(request)  # json.dumps defaults to ASCII.
                if not self._condition.wait_for(lambda: self._closed or self._pending[rid] is not None, timeout):
                    self._rpc_failure(method, rid, started, 'timeout')
                    raise GatewayTransportError('Hermes RPC timed out; reconcile its receipt')
                frame = self._pending[rid]
                if frame is None:
                    self._rpc_failure(method, rid, started, 'disconnected')
                    raise GatewayTransportError(self._read_error or 'Hermes RPC outcome unknown; reconcile its receipt')
                if 'error' in frame:
                    error = frame['error']
                    data = error.get('data') if isinstance(error.get('data'), dict) else {}
                    reason = data.get('reason') or error.get('message')
                    safe = reason if isinstance(reason, str) and re.fullmatch(r'[a-zA-Z0-9_]{1,80}', reason) else 'request_failed'
                    compacted = (safe == 'invalid_params' and data.get('field') == 'target_message_id'
                                 and isinstance(data.get('detail'), str)
                                 and data['detail'].startswith('compacted:'))
                    raise GatewayRefusal(safe, error.get('code'), compacted_target=compacted,
                                         field=data.get('field'), detail=data.get('detail'))
                return frame['result']
            except (OSError, ConnectionClosed) as exc:
                self._rpc_failure(method, rid, started, type(exc).__name__)
                raise GatewayTransportError('Hermes RPC outcome unknown; reconcile its receipt') from exc
            finally:
                self._pending.pop(rid, None)

    @property
    def closed(self):
        return self._closed

    def close(self):
        _unregister(self)
        with self._condition:
            self._closed = True
            self._condition.notify_all()
        self._socket.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
