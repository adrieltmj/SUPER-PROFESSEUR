"""Opt-in transactional reservation binding for fixed digest tasks only."""
import hashlib
import hmac
from .sapiens_v7_interlink import DurableRegistry, sign_receipt, _hex
from .sapiens_v7_node_registry import NodeUnavailable, MIB
from .sapiens_v7_federation import DigestLedger, MAX_PAYLOAD, TaskRefused
from .sapiens_v7_resilient_transport import ResilientSession


def _expected(payload):
    if not isinstance(payload, bytes) or not 1 <= len(payload) <= MAX_PAYLOAD:
        raise TaskRefused('Invalid digest payload')
    return hashlib.sha256(payload).hexdigest()


def _receipt(node, token, result):
    return {'node': node, 'token': token, 'stopped': True,
            'result_sha256': hashlib.sha256(result).hexdigest()}


class DigestOrchestrator(DurableRegistry):
    """Dedicated private coordinator DB; no generic execution or networking setup."""
    def __init__(self, path, keys, pins, *, initialize=False, **kwargs):
        if (not isinstance(pins, dict) or not isinstance(keys, dict) or set(pins) != set(keys)
                or any(not _hex(p, 64) for p in pins.values()) or len(set(pins.values())) != len(pins)):
            raise ValueError('Distinct node certificate pins required')
        self.pins = dict(pins)
        super().__init__(path, keys, initialize=initialize, **kwargs)
        with self._transaction() as db:
            if initialize is True:
                db.execute('CREATE TABLE digest_jobs (id TEXT PRIMARY KEY, token TEXT UNIQUE NOT NULL, node TEXT NOT NULL, pin TEXT NOT NULL, expected TEXT NOT NULL, state TEXT NOT NULL, result TEXT)')
            db.execute('SELECT id,token,node,pin,expected,state,result FROM digest_jobs LIMIT 1')

    def reserve(self, *args, **kwargs):
        raise NodeUnavailable('Use prepare_digest for bound reservations')

    def confirm(self, *args, **kwargs):
        raise NodeUnavailable('Use confirm_digest for bound reservations')

    def _job(self, db, job_id):
        row = db.execute('SELECT token,node,pin,expected,state,result FROM digest_jobs WHERE id=?', (job_id,)).fetchone()
        if row is None:
            return None
        token, node, pin, expected, state, result = row
        if (not _hex(token,32) or node not in self.pins or pin != self.pins[node]
                or not _hex(expected,64) or state not in ('prepared','dispatched','completed')
                or (result != expected if state == 'completed' else result is not None)):
            raise TaskRefused('Invalid persisted task')
        return {'id':job_id,'token':token,'node':node,'pin':pin,'expected':expected,'state':state,'result':result}

    def prepare_digest(self, job_id, payload, *, authorized=False, seconds=30):
        if authorized is not True or not _hex(job_id,32):
            raise TaskRefused('Explicit authorization and task identity required')
        expected = _expected(payload)
        with self.lock, self._transaction() as db:
            self._load(db)
            job = self._job(db,job_id)
            if job is not None:
                if job['expected'] != expected:
                    raise TaskRefused('Task identity conflict')
                return job
            if db.execute('SELECT COUNT(*) FROM digest_jobs').fetchone()[0] >= 1024:
                raise TaskRefused('Task history full')
            lease = self.planner.reserve('cpu', MIB, authorized=True, seconds=seconds)
            db.execute('INSERT INTO reservations VALUES (?,?,?,?,?,?)', (lease.token,lease.node,lease.backend,lease.ram,lease.deadline,self.epoch))
            db.execute('INSERT INTO digest_jobs VALUES (?,?,?,?,?,?,NULL)', (job_id,lease.token,lease.node,self.pins[lease.node],expected,'prepared'))
            return self._job(db,job_id)

    def get_job(self, job_id):
        if not _hex(job_id,32):
            raise TaskRefused('Invalid task identity')
        with self.lock, self._transaction() as db:
            return self._job(db,job_id)

    def confirm_digest(self, job_id, result, signature):
        """Accept an authenticated terminal receipt; completion and release are atomic."""
        if not _hex(job_id,32) or not isinstance(result,bytes) or len(result)!=64 or not _hex(signature,64):
            raise TaskRefused('Invalid terminal result')
        with self.lock, self._transaction() as db:
            self._load(db)
            job = self._job(db,job_id)
            if job is None or job['state']=='prepared' or result != job['expected'].encode('ascii'):
                raise TaskRefused('Unexpected terminal result')
            receipt = _receipt(job['node'],job['token'],result)
            if not hmac.compare_digest(signature,sign_receipt(receipt,self.keys[job['node']])):
                raise TaskRefused('Invalid terminal authentication')
            if job['state']=='completed':
                return job
            lease = self.planner.leases.get(job['token'])
            if lease is None or lease.node != job['node']:
                raise TaskRefused('Missing task reservation')
            db.execute("UPDATE digest_jobs SET state='completed',result=? WHERE id=?", (job['expected'],job_id))
            db.execute('DELETE FROM reservations WHERE token=?',(job['token'],))
            return self._job(db,job_id)

    def exchange(self, session, job_id, payload, *, authorized=False):
        if authorized is not True or not isinstance(session,ResilientSession) or not _hex(job_id,32):
            raise TaskRefused('Unapproved task exchange')
        expected = _expected(payload)
        with self.lock, self._transaction() as db:
            self._load(db)
            job = self._job(db,job_id)
            if job is None or job['expected']!=expected or job['pin']!=session.peer_sha256 or job['state']!='prepared':
                raise TaskRefused('Task not eligible for dispatch')
            lease = self.planner.leases.get(job['token'])
            if lease is None or lease.node!=job['node'] or self.planner.clock()>=lease.deadline:
                raise TaskRefused('Reservation unavailable')
            db.execute("UPDATE digest_jobs SET state='dispatched' WHERE id=?",(job_id,))
        # After the durable claim, a failed exchange stays uncertain. No automatic resend.
        try:
            session.send(job['token'].encode('ascii')+payload)
            reply = session.receive()
            if len(reply)!=160 or reply[:32]!=job['token'].encode('ascii'):
                raise TaskRefused('Invalid terminal frame')
            return self.confirm_digest(job_id,reply[32:96],reply[96:].decode('ascii'))
        except Exception:
            session.close()
            raise


def serve_reserved_digest(session, ledger, node, key, *, authorized=False):
    if (authorized is not True or not isinstance(session,ResilientSession) or not isinstance(ledger,DigestLedger)
            or session.peer_sha256!=ledger.peer_sha256 or not isinstance(key,bytes) or len(key)<32):
        raise TaskRefused('Unapproved worker session')
    try:
        raw = session.receive()
        if not 33<=len(raw)<=32+MAX_PAYLOAD:
            raise TaskRefused('Invalid task frame')
        token = raw[:32].decode('ascii')
        result = ledger.execute(token,raw[32:],authorized=True).encode('ascii')
        signature = sign_receipt(_receipt(node,token,result),key)
        session.send(raw[:32]+result+signature.encode('ascii'))
    except Exception:
        session.close()
        raise
