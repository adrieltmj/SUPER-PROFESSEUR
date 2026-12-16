"""Opt-in fixed digest task protocol with durable at-most-once admission."""
import hashlib
import os
from pathlib import Path
import re
import sqlite3
from contextlib import contextmanager
from .sapiens_v7_resilient_transport import ResilientSession

MAX_PAYLOAD = 65536
MAX_TASKS = 1024


class TaskRefused(RuntimeError):
    pass


def _hex(value, length):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{%d}' % length, value) is not None


def _digest(payload):
    return hashlib.sha256(payload).hexdigest()


class DigestLedger:
    """One trusted coordinator pin per database; no eviction of task identities."""
    def __init__(self, path, peer_sha256, *, initialize=False):
        if not _hex(peer_sha256, 64):
            raise ValueError('Invalid coordinator pin')
        self.path = Path(path).absolute()
        self.peer_sha256 = peer_sha256
        if initialize is True:
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            with self._transaction(check=False) as db:
                db.execute('CREATE TABLE owner (id INTEGER PRIMARY KEY CHECK(id=1), pin TEXT NOT NULL)')
                db.execute('INSERT INTO owner VALUES (1,?)', (peer_sha256,))
                db.execute('CREATE TABLE tasks (token TEXT PRIMARY KEY, request_digest TEXT NOT NULL, result TEXT)')
        with self._transaction():
            pass

    @contextmanager
    def _transaction(self, check=True):
        db = None
        try:
            db = sqlite3.connect(self.path.as_uri()+'?mode=rw', uri=True, timeout=.5, isolation_level=None)
            db.execute('BEGIN IMMEDIATE')
            if check and db.execute('SELECT pin FROM owner WHERE id=1').fetchone() != (self.peer_sha256,):
                raise TaskRefused('Coordinator identity mismatch')
            yield db
            db.commit()
        except (sqlite3.Error, OSError) as exc:
            raise TaskRefused('Task store unavailable') from exc
        finally:
            if db is not None:
                db.close()

    def execute(self, token, payload, *, authorized=False):
        if authorized is not True:
            raise TaskRefused('Explicit local task authorization required')
        if not _hex(token,32) or not isinstance(payload, bytes) or not 1 <= len(payload) <= MAX_PAYLOAD:
            raise TaskRefused('Invalid digest task')
        request = hashlib.sha256(b'SAPIENS-DIGEST-V1\0'+payload).hexdigest()
        with self._transaction() as db:
            row = db.execute('SELECT request_digest,result FROM tasks WHERE token=?',(token,)).fetchone()
            if row is not None:
                if row[0] != request or not _hex(row[1],64):
                    raise TaskRefused('Task identity conflict or uncertain execution')
                return row[1]
            if db.execute('SELECT COUNT(*) FROM tasks').fetchone()[0] >= MAX_TASKS:
                raise TaskRefused('Task history full')
            db.execute('INSERT INTO tasks VALUES (?,?,NULL)',(token,request))
        # Claim is durable before starting. An uncertain outcome is never retried.
        result = _digest(payload)
        if not _hex(result,64):
            raise TaskRefused('Invalid task result')
        with self._transaction() as db:
            cursor = db.execute('UPDATE tasks SET result=? WHERE token=? AND request_digest=? AND result IS NULL',(result,token,request))
            if cursor.rowcount != 1:
                raise TaskRefused('Task claim unavailable')
        return result


def serve_digest(session, ledger, *, authorized=False):
    """One fixed SHA-256 request, token + raw bytes; never evaluates supplied code."""
    if authorized is not True or not isinstance(session, ResilientSession) or session.peer_sha256 != ledger.peer_sha256:
        raise TaskRefused('Unapproved task session')
    try:
        message = session.receive()
        if not 33 <= len(message) <= 32+MAX_PAYLOAD:
            raise TaskRefused('Invalid task frame')
        token = message[:32].decode('ascii')
        result = ledger.execute(token,message[32:],authorized=True)
        session.send(token.encode('ascii')+result.encode('ascii'))
    except Exception:
        session.close()
        raise
