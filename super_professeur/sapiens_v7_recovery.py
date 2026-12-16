"""Read-only recovery of completed fixed digest tasks; never dispatches work."""
from .sapiens_v7_federation import DigestLedger, TaskRefused, _hex
from .sapiens_v7_orchestration import DigestOrchestrator, _receipt
from .sapiens_v7_interlink import sign_receipt
from .sapiens_v7_resilient_transport import ResilientSession

PREFIX = b'SAPIENS-RECOVERY-V1\0'


def completed_digest(ledger, token):
    if not isinstance(ledger, DigestLedger) or not _hex(token, 32):
        raise TaskRefused('Invalid recovery lookup')
    with ledger._transaction() as db:
        row = db.execute('SELECT request_digest,result FROM tasks WHERE token=?', (token,)).fetchone()
        if row is None or not _hex(row[0],64) or not _hex(row[1],64):
            raise TaskRefused('No confirmed result available')
        return row[1].encode('ascii')


def serve_recovery(session, ledger, node, key, *, authorized=False):
    """Explicit recovery-only session; distinct from the execution handler."""
    if (authorized is not True or not isinstance(session,ResilientSession)
            or not isinstance(ledger,DigestLedger) or session.peer_sha256!=ledger.peer_sha256
            or not isinstance(key,bytes) or len(key)<32):
        raise TaskRefused('Unapproved recovery session')
    try:
        raw = session.receive()
        if len(raw)!=len(PREFIX)+32 or not raw.startswith(PREFIX):
            raise TaskRefused('Invalid recovery frame')
        token = raw[len(PREFIX):].decode('ascii')
        result = completed_digest(ledger,token)
        signature = sign_receipt(_receipt(node,token,result),key)
        session.send(token.encode('ascii')+result+signature.encode('ascii'))
    finally:
        session.close()


def recover_digest(orchestrator, session, job_id, *, authorized=False):
    if (authorized is not True or not isinstance(orchestrator,DigestOrchestrator)
            or not isinstance(session,ResilientSession) or not _hex(job_id,32)):
        raise TaskRefused('Unapproved recovery exchange')
    try:
        job = orchestrator.get_job(job_id)
        if job is None or job['state']!='dispatched' or job['pin']!=session.peer_sha256:
            raise TaskRefused('Task not eligible for recovery')
        session.send(PREFIX+job['token'].encode('ascii'))
        reply = session.receive()
        if len(reply)!=160 or reply[:32]!=job['token'].encode('ascii'):
            raise TaskRefused('Invalid recovered receipt')
        return orchestrator.confirm_digest(job_id,reply[32:96],reply[96:].decode('ascii'))
    finally:
        session.close()
