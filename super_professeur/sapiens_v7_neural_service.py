"""Explicitly started, bounded mutual TLS worker service for independent inference."""
import ipaddress
import re
import socket
import ssl
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore
from .sapiens_v7_neural_network import NeuralLedger, serve_neural
from .sapiens_v7_resilient_transport import ResilientSession


class NeuralWorkerService:
    def __init__(self, host, port, context, ledger, node, key, *, authorized=False, connections=4, timeout=10):
        if (authorized is not True or not isinstance(context,ssl.SSLContext)
                or context.protocol!=ssl.PROTOCOL_TLS_SERVER or context.verify_mode!=ssl.CERT_REQUIRED
                or context.minimum_version!=ssl.TLSVersion.TLSv1_3 or context.maximum_version!=ssl.TLSVersion.TLSv1_3
                or not isinstance(ledger,NeuralLedger) or not isinstance(node,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,48}',node)
                or not isinstance(key,bytes) or len(key)<32 or type(connections) is not int or not 1<=connections<=8
                or type(timeout) is not int or not 1<=timeout<=30 or type(port) is not int or not 0<=port<=65535):
            raise ValueError('Unapproved worker service')
        ip=ipaddress.ip_address(host)
        if ip.is_unspecified or ip.is_multicast:raise ValueError('Explicit unicast bind address required')
        self.context,self.ledger,self.node,self.key,self.timeout=context,ledger,node,key,timeout
        self.slots=BoundedSemaphore(connections)
        self.pool=ThreadPoolExecutor(max_workers=connections,thread_name_prefix='sp-neural')
        self.listener=socket.socket(socket.AF_INET6 if ip.version==6 else socket.AF_INET,socket.SOCK_STREAM)
        try:
            self.listener.bind((str(ip),port));self.listener.listen(connections);self.listener.settimeout(.2)
        except BaseException:
            self.listener.close();self.pool.shutdown(wait=True);raise
        self.address=self.listener.getsockname()

    def _handle(self,raw):
        tls=None
        try:
            raw.settimeout(self.timeout)
            tls=self.context.wrap_socket(raw,server_side=True)
            session=ResilientSession(tls,self.ledger.peer_sha256,timeout=self.timeout)
            serve_neural(session,self.ledger,self.node,self.key,authorized=True)
        except Exception:
            # Do not disclose private task inputs or credentials to peers.
            # An uncertain durable claim is retained for recovery.
            pass
        finally:
            if tls is not None:tls.close()
            raw.close();self.slots.release()

    def serve(self,stop):
        """One accept loop, external stop event. No new work after stop is observed."""
        try:
            while not stop.is_set():
                try:raw,_=self.listener.accept()
                except socket.timeout:continue
                if stop.is_set() or not self.slots.acquire(blocking=False):
                    raw.close();continue
                try:self.pool.submit(self._handle,raw)
                except BaseException:
                    raw.close();self.slots.release();raise
        finally:
            self.listener.close()
            self.pool.shutdown(wait=True)
