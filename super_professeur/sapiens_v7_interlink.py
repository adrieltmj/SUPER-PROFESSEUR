"""Durable local reservations and authenticated terminal receipts; no transport."""
from contextlib import contextmanager
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import time
import uuid
from threading import Lock
from .sapiens_v7_node_registry import NodeRegistry, NodeUnavailable, Lease, BACKENDS, MIB


def _hex(value, length):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{%d}' % length, value) is not None


def _message(receipt):
    if (not isinstance(receipt, dict) or set(receipt) != {'node','token','result_sha256','stopped'}
            or not isinstance(receipt['node'], str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,48}', receipt['node'])
            or not _hex(receipt['token'], 32) or not _hex(receipt['result_sha256'], 64)
            or receipt['stopped'] is not True):
        raise NodeUnavailable('Invalid terminal receipt')
    return b'SAPIENS-V7-STOP-V1\0'+json.dumps(receipt, sort_keys=True, separators=(',',':')).encode('ascii')


def sign_receipt(receipt, key):
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('Invalid node key')
    return hmac.new(key, _message(receipt), hashlib.sha256).hexdigest()


class DurableRegistry:
    """Trusted local coordinator; SQLite serializes reservations across instances."""
    def __init__(self, path, keys, *, initialize=False, clock=time.monotonic):
        if (not isinstance(keys, dict) or any(not isinstance(k, bytes) or len(k)<32 for k in keys.values())
                or len(set(keys.values())) != len(keys)):
            raise ValueError('Distinct node keys required')
        self.planner = NodeRegistry(list(keys), clock=clock)
        self.keys = dict(keys)
        self.path = Path(path).absolute()
        self.epoch = uuid.uuid4().hex
        self.lock = Lock()
        if initialize is True:
            fd = os.open(self.path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600)
            os.close(fd)
            with self._transaction(check=False) as db:
                db.execute('CREATE TABLE reservations (token TEXT PRIMARY KEY, node TEXT NOT NULL, backend TEXT NOT NULL, ram INTEGER NOT NULL, deadline REAL NOT NULL, epoch TEXT NOT NULL)')
        with self._transaction() as db:
            self._load(db)

    @contextmanager
    def _transaction(self, check=True):
        db = None
        try:
            # The caller must supply a private, trusted local directory; no auto-recreation.
            db = sqlite3.connect(self.path.as_uri()+'?mode=rw', uri=True, timeout=.5, isolation_level=None)
            db.execute('BEGIN IMMEDIATE')
            if check:
                db.execute('SELECT token,node,backend,ram,deadline,epoch FROM reservations LIMIT 1')
            yield db
            db.commit()
        except (sqlite3.Error, OSError) as exc:
            raise NodeUnavailable('Durable reservation store unavailable') from exc
        finally:
            if db is not None:
                db.close()

    def _load(self, db):
        rows = db.execute('SELECT token,node,backend,ram,deadline,epoch FROM reservations LIMIT 129').fetchall()
        if len(rows)>128:
            raise NodeUnavailable('Invalid durable reservation count')
        leases = {}
        for token,node,backend,ram,deadline,epoch in rows:
            if (not _hex(token,32) or node not in self.keys or backend not in BACKENDS
                    or type(ram) is not int or not MIB<=ram<=2**50 or type(deadline) not in (int,float)
                    or not math.isfinite(deadline) or not _hex(epoch,32)):
                raise NodeUnavailable('Invalid durable reservation')
            # Prior coordinator incarnations remain quarantined until a signed stop.
            leases[token] = Lease(token,node,backend,ram,deadline if epoch==self.epoch else float('-inf'))
        self.planner.leases = leases

    def observe(self, node, backends, slots, ram):
        with self.lock:
            self.planner.observe(node,backends,slots,ram)

    def reserve(self, backend, ram, *, authorized=False, seconds=30):
        with self.lock, self._transaction() as db:
            self._load(db)
            lease = self.planner.reserve(backend,ram,authorized=authorized,seconds=seconds)
            db.execute('INSERT INTO reservations VALUES (?,?,?,?,?,?)',
                       (lease.token,lease.node,lease.backend,lease.ram,lease.deadline,self.epoch))
            return lease

    def confirm(self, receipt, signature, result):
        if not isinstance(result, bytes) or len(result)>1024*1024 or not _hex(signature,64):
            raise NodeUnavailable('Invalid receipt payload')
        message = _message(receipt)
        key = self.keys.get(receipt['node'])
        if key is None or not hmac.compare_digest(signature,hmac.new(key,message,hashlib.sha256).hexdigest()):
            raise NodeUnavailable('Invalid receipt authentication')
        if not hmac.compare_digest(receipt['result_sha256'],hashlib.sha256(result).hexdigest()):
            raise NodeUnavailable('Result digest mismatch')
        with self.lock, self._transaction() as db:
            self._load(db)
            lease = self.planner.leases.get(receipt['token'])
            if lease is None or lease.node != receipt['node']:
                raise NodeUnavailable('Unknown or mismatched reservation')
            db.execute('DELETE FROM reservations WHERE token=?',(lease.token,))
        return {'node':lease.node,'result_sha256':receipt['result_sha256'],'released':True}

    def status(self):
        with self.lock, self._transaction() as db:
            self._load(db)
            return {**self.planner.status(),'scope':'durable_local_planning_only','authenticated_stop_receipts':True}
