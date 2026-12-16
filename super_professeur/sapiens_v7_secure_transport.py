"""Mutual TLS configuration and bounded peer-bound frames; no socket activation."""
import hashlib
import hmac
import re
import ssl
import struct

MAX_FRAME = 1024 * 1024


def tls_context(*, server, ca, certificate, private_key):
    if type(server) is not bool or not all((ca, certificate, private_key)):
        raise ValueError('Explicit mutual TLS credentials required')
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.load_verify_locations(cafile=ca)
    ctx.load_cert_chain(certificate, private_key)
    if server:
        ctx.num_tickets = 0
    else:
        ctx.check_hostname = True
        ctx.hostname_checks_common_name = False
    return ctx


def require_peer(connection, expected_sha256):
    """Call only after a verified TLS handshake using the context above."""
    if not isinstance(expected_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', expected_sha256):
        raise ValueError('Invalid peer fingerprint')
    if connection.version() != 'TLSv1.3' or connection.context.verify_mode != ssl.CERT_REQUIRED:
        raise ssl.SSLError('Unverified TLS session')
    cert = connection.getpeercert(binary_form=True)
    if not cert or not hmac.compare_digest(hashlib.sha256(cert).hexdigest(), expected_sha256):
        raise ssl.SSLError('Peer identity mismatch')
    return expected_sha256


class SessionFrames:
    """One ordered TLS session, one writer and reader; discard on any frame error."""
    def __init__(self):
        self.sent = self.received = 0
        self.failed = False

    def encode(self, payload):
        if self.failed or not isinstance(payload, bytes) or not 1 <= len(payload) <= MAX_FRAME or self.sent >= 2**64-1:
            self.failed = True
            raise ValueError('Invalid outgoing frame')
        self.sent += 1
        return struct.pack('!IQ', len(payload), self.sent)+payload

    def decode(self, frame):
        if self.failed or not isinstance(frame, bytes) or not 13 <= len(frame) <= MAX_FRAME+12:
            self.failed = True
            raise ValueError('Invalid incoming frame')
        size, sequence = struct.unpack('!IQ', frame[:12])
        if size != len(frame)-12 or sequence != self.received+1:
            self.failed = True
            raise ValueError('Frame size or sequence mismatch')
        self.received = sequence
        return frame[12:]
