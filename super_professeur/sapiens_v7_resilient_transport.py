"""Bounded blocking exchanges over an already connected, authenticated TLS socket."""
import math
import ssl
import struct
import time
from .sapiens_v7_secure_transport import MAX_FRAME, SessionFrames, require_peer


class TransportFailure(RuntimeError):
    pass


class ResilientSession:
    """Single-owner session; no concurrent operations, reconnect or automatic retry."""
    def __init__(self, connection, peer_sha256, *, timeout=10):
        if not isinstance(connection, ssl.SSLSocket):
            raise ValueError('TLS socket required')
        self.connection = connection
        self.closed = False
        self.frames = SessionFrames()
        try:
            if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 30:
                raise ValueError('Invalid exchange timeout')
            if connection.context.protocol == ssl.PROTOCOL_TLS_CLIENT and not connection.context.check_hostname:
                raise ssl.SSLError('Hostname verification required')
            self.peer_sha256 = require_peer(connection, peer_sha256)
            self.timeout = timeout
        except Exception:
            self.close()
            raise

    def close(self):
        if not self.closed:
            self.closed = True
            self.connection.close()

    def _deadline(self):
        if self.closed:
            raise TransportFailure('Session closed')
        return time.monotonic()+self.timeout

    def _remaining(self, end):
        remaining = end-time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Exchange deadline exceeded')
        self.connection.settimeout(remaining)

    def _read_exact(self, length, end):
        data = bytearray()
        while len(data) < length:
            self._remaining(end)
            part = self.connection.recv(min(65536, length-len(data)))
            if not part:
                raise EOFError('Incomplete TLS frame')
            data.extend(part)
        return bytes(data)

    def send(self, payload):
        end = self._deadline()
        try:
            frame = self.frames.encode(payload)
            self._remaining(end)
            self.connection.sendall(frame)
            self._remaining(end)
        except (OSError, ValueError, EOFError) as exc:
            self.close()
            raise TransportFailure('TLS send failed; session closed') from exc

    def receive(self):
        end = self._deadline()
        try:
            header = self._read_exact(12, end)
            length, sequence = struct.unpack('!IQ', header)
            if not 1 <= length <= MAX_FRAME or sequence != self.frames.received+1:
                raise ValueError('Invalid frame header')
            payload = self._read_exact(length, end)
            self._remaining(end)
            return self.frames.decode(header+payload)
        except (OSError, ValueError, EOFError) as exc:
            self.close()
            raise TransportFailure('TLS receive failed; session closed') from exc
