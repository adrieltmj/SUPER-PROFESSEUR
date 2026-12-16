from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import socket
import ssl
import struct
import time
import pytest
from test_v7_secure_transport import credentials, contexts, fingerprint
from super_professeur.sapiens_v7_resilient_transport import ResilientSession, TransportFailure
from super_professeur.sapiens_v7_secure_transport import MAX_FRAME, SessionFrames


@contextmanager
def connected(root):
    server, client = contexts(root)
    a,b = socket.socketpair()
    a.settimeout(3); b.settimeout(3)
    s=c=None
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future=pool.submit(server.wrap_socket,a,server_side=True)
            c=client.wrap_socket(b,server_hostname='server')
            s=future.result(4)
        yield s,c
    finally:
        if s is not None:s.close()
        if c is not None:c.close()
        a.close();b.close()


def test_real_tls_roundtrip(credentials):
    with connected(credentials) as (s,c):
        a=ResilientSession(s,fingerprint(credentials,'client'))
        b=ResilientSession(c,fingerprint(credentials,'server'))
        b.send(b'request');assert a.receive()==b'request'
        a.send(b'reply');assert b.receive()==b'reply'
        b.send(b'second');assert a.receive()==b'second'
        a.close();a.close()
        with pytest.raises(TransportFailure):a.receive()


def test_fragmented_and_coalesced_frames(credentials):
    with connected(credentials) as (s,c):
        a=ResilientSession(s,fingerprint(credentials,'client'))
        f=SessionFrames();raw=f.encode(b'abc')+f.encode(b'def')
        for part in (raw[:3],raw[3:13],raw[13:]):c.sendall(part)
        assert a.receive()==b'abc' and a.receive()==b'def'


def test_invalid_header_rejected_without_body(credentials):
    for length,sequence in ((MAX_FRAME+1,1),(1,2),(0,1)):
        with connected(credentials) as (s,c):
            a=ResilientSession(s,fingerprint(credentials,'client'),timeout=.5)
            c.sendall(struct.pack('!IQ',length,sequence))
            with pytest.raises(TransportFailure):a.receive()
            assert a.closed and isinstance(s.fileno(),int) and s.fileno()==-1


def test_partial_frame_disconnect(credentials):
    with connected(credentials) as (s,c):
        a=ResilientSession(s,fingerprint(credentials,'client'))
        c.sendall(struct.pack('!IQ',12,1)+b'abc');c.close()
        with pytest.raises(TransportFailure):a.receive()
        assert a.closed


def test_partial_frame_total_timeout(credentials):
    with connected(credentials) as (s,c):
        a=ResilientSession(s,fingerprint(credentials,'client'),timeout=.12)
        c.sendall(struct.pack('!IQ',12,1)+b'a')
        start=time.monotonic()
        with pytest.raises(TransportFailure):a.receive()
        assert time.monotonic()-start<2 and a.closed
        with pytest.raises(TransportFailure):a.receive()


def test_wrong_pin_and_invalid_send_close(credentials):
    with connected(credentials) as (s,c):
        with pytest.raises(ssl.SSLError):ResilientSession(s,'0'*64)
        assert s.fileno()==-1
    with connected(credentials) as (s,c):
        a=ResilientSession(s,fingerprint(credentials,'client'))
        with pytest.raises(TransportFailure):a.send(b'')
        assert a.closed
