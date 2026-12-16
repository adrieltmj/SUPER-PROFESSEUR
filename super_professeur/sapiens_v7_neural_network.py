"""Opt-in distributed independent inference, durable recovery, no cloud provisioning."""
import hashlib
import hmac
import ipaddress
import json
import os
import re
import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from .sapiens_v7_interlink import DurableRegistry, sign_receipt
from .sapiens_v7_node_registry import NodeUnavailable, MIB
from .sapiens_v7_federation import DigestLedger, TaskRefused
from .sapiens_v7_resilient_transport import ResilientSession, TransportFailure

MODELS = frozenset(('HuggingFaceTB/SmolLM2-135M-Instruct', 'HuggingFaceTB/SmolLM2-360M-Instruct',
                    'Qwen/Qwen2.5-1.5B-Instruct', 'Qwen/Qwen2.5-Math-1.5B-Instruct'))
BACKENDS = ('cpu', 'cuda', 'rocm', 'mps')
MAX_WIRE = 131072


def hex_id(value, size=32):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{%d}' % size, value) is not None


def wire(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')
    if len(raw) > MAX_WIRE:
        raise TaskRefused('Neural message too large')
    return raw


def parse(raw):
    if len(raw) > MAX_WIRE:
        raise TaskRefused('Neural message too large')
    def unique(pairs):
        out = {}
        for k,v in pairs:
            if k in out:
                raise TaskRefused('Duplicate field')
            out[k] = v
        return out
    try:
        return json.loads(raw, object_pairs_hook=unique, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite value')))
    except (ValueError, RecursionError) as exc:
        raise TaskRefused('Invalid neural message') from exc


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate(p):
    if (not isinstance(p, dict) or set(p) != {'model','revision','instruction','max_output_tokens','backend','device'}
            or not isinstance(p['model'],str) or p['model'] not in MODELS or not hex_id(p['revision'],40)
            or not isinstance(p['instruction'],str) or not p['instruction'].strip() or len(p['instruction'])>12000
            or type(p['max_output_tokens']) is not int or not 1<=p['max_output_tokens']<=384
            or not isinstance(p['backend'],str) or p['backend'] not in BACKENDS or type(p['device']) is not int or not 0<=p['device']<64
            or (p['backend']=='cpu' and p['device']!=0)):
        raise TaskRefused('Invalid neural request')
    return digest(b'SAPIENS-NEURAL-V1\0'+wire(p))


def checked(result, p):
    if (not isinstance(result,dict) or set(result)!={'text','provider','backend'}
            or not isinstance(result['text'],str) or not result['text'].strip() or len(result['text'])>20000
            or result['provider']!=p['model']+'@'+p['revision'] or result['backend']!=p['backend']):
        raise TaskRefused('Invalid neural result')
    wire(result)
    return result


def run_neural(p):
    """Production adapter to existing supervised, local-only checkpoint engines."""
    validate(p)
    cpu={k:p[k] for k in ('model','revision','instruction','max_output_tokens')}
    if p['backend']=='cpu':
        from .sapiens_v7_cpu_worker import supervised_generate
        result=supervised_generate(cpu)
        return checked({'text':result.text,'provider':result.provider,'backend':'cpu'},p)
    from .sapiens_v7_universal_compute import run_experiment
    report=run_experiment({'cpu':cpu,'backend':p['backend'],'device':p['device'],'allow_cpu_fallback':False},authorized=True)
    return checked({**report['result'],'backend':report['backend']},p)


def receipt(node, token, request, result):
    return {'node':node,'token':token,'stopped':True,'result_sha256':digest(wire({'request':request,'result':result}))}


class NeuralLedger(DigestLedger):
    """Dedicated worker database; durable claim before any inference, no eviction."""
    def __init__(self,path,peer_sha256,allowed,*,initialize=False,runner=run_neural):
        self.allowed=frozenset(allowed)  # trusted operator tuples: model, revision, backend, device
        if not self.allowed or len(self.allowed)>256:
            raise ValueError('Explicit worker model allowlist required')
        for x in self.allowed:
            if not isinstance(x,tuple) or len(x)!=4:raise ValueError('Invalid allowlist entry')
            validate(dict(model=x[0],revision=x[1],backend=x[2],device=x[3],instruction='check',max_output_tokens=1))
        self.runner=runner
        super().__init__(path,peer_sha256,initialize=initialize)
        with self._transaction() as db:
            if initialize is True:
                db.execute('CREATE TABLE neural (token TEXT PRIMARY KEY, request TEXT NOT NULL, result TEXT)')
            db.execute('SELECT token,request,result FROM neural LIMIT 1')

    def execute(self,token,payload,*,authorized=False):
        if authorized is not True or not hex_id(token):
            raise TaskRefused('Unapproved task')
        p=parse(wire(payload)); request=validate(p)
        if (p['model'],p['revision'],p['backend'],p['device']) not in self.allowed:
            raise TaskRefused('Checkpoint or backend not permitted')
        with self._transaction() as db:
            row=db.execute('SELECT request,result FROM neural WHERE token=?',(token,)).fetchone()
            if row is not None:
                if row[0]!=request or row[1] is None:raise TaskRefused('Conflicting or uncertain task')
                return checked(parse(row[1].encode('ascii')),p)
            if db.execute('SELECT COUNT(*) FROM neural').fetchone()[0]>=4096:raise TaskRefused('History full')
            db.execute('INSERT INTO neural VALUES (?,?,NULL)',(token,request))
        result=checked(self.runner(p),p)
        with self._transaction() as db:
            if db.execute('UPDATE neural SET result=? WHERE token=? AND request=? AND result IS NULL',(wire(result).decode('ascii'),token,request)).rowcount!=1:
                raise TaskRefused('Claim lost')
        return result

    def recover(self,token,request):
        if not hex_id(token) or not hex_id(request,64):raise TaskRefused('Invalid recovery')
        with self._transaction() as db:
            row=db.execute('SELECT request,result FROM neural WHERE token=?',(token,)).fetchone()
            if row is None or row[0]!=request or row[1] is None:return None
            return parse(row[1].encode('ascii'))


def serve_neural(session,ledger,node,key,*,authorized=False):
    """One explicit authenticated request per connection; recovery never executes."""
    if authorized is not True or not isinstance(session,ResilientSession) or not isinstance(ledger,NeuralLedger) or session.peer_sha256!=ledger.peer_sha256 or not isinstance(key,bytes) or len(key)<32 or not isinstance(node,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,48}',node):
        raise TaskRefused('Unapproved session')
    try:
        m=parse(session.receive())
        if not isinstance(m,dict) or not hex_id(m.get('token')) or not hex_id(m.get('request'),64):raise TaskRefused('Invalid task frame')
        token,request=m['token'],m['request']
        if set(m)=={'op','token','request','payload'} and m['op']=='execute' and validate(m['payload'])==request:
            result=ledger.execute(token,m['payload'],authorized=True)
        elif set(m)=={'op','token','request'} and m['op']=='recover':
            result=ledger.recover(token,request)
        else:raise TaskRefused('Invalid operation')
        if result is None:
            session.send(wire({'token':token,'request':request,'state':'pending'}));return
        signature=sign_receipt(receipt(node,token,request,result),key)
        session.send(wire({'token':token,'request':request,'state':'completed','result':result,'signature':signature}))
    finally:session.close()


class NeuralCoordinator(DurableRegistry):
    """Private dedicated DB, atomic reservations and task completion."""
    def __init__(self,path,keys,pins,*,initialize=False,**kw):
        if not isinstance(pins,dict) or not isinstance(keys,dict) or set(pins)!=set(keys) or any(not hex_id(p,64) for p in pins.values()) or len(set(pins.values()))!=len(pins):raise ValueError('Distinct peer pins required')
        self.pins=dict(pins)
        super().__init__(path,keys,initialize=initialize,**kw)
        with self._transaction() as db:
            if initialize is True:db.execute('CREATE TABLE neural_jobs (id TEXT PRIMARY KEY, token TEXT UNIQUE NOT NULL,node TEXT NOT NULL,pin TEXT NOT NULL,request TEXT NOT NULL,state TEXT NOT NULL,result TEXT)')
            db.execute('SELECT id,token,node,pin,request,state,result FROM neural_jobs LIMIT 1')

    def reserve(self,*a,**kw):raise NodeUnavailable('Use prepare')
    def confirm(self,*a,**kw):raise NodeUnavailable('Use finish')

    def _job(self,db,jid):
        row=db.execute('SELECT token,node,pin,request,state,result FROM neural_jobs WHERE id=?',(jid,)).fetchone()
        if row is None:return None
        token,node,pin,request,state,result=row
        if not hex_id(token) or self.pins.get(node)!=pin or not hex_id(request,64) or state not in ('prepared','dispatched','completed','cancelled') or (state=='completed')!=(result is not None):raise TaskRefused('Invalid stored job')
        return dict(token=token,node=node,pin=pin,request=request,state=state,result=None if result is None else parse(result.encode('ascii')))

    def prepare(self,jid,p,ram,*,authorized=False,target_node=None):
        if authorized is not True or not hex_id(jid):raise TaskRefused('Unapproved job')
        request=validate(p)
        # The caller supplies a conservative host RAM allowance, not GPU capacity.
        with self.lock,self._transaction() as db:
            self._load(db);job=self._job(db,jid)
            if job is not None:
                if job['request']!=request or (target_node is not None and job['node']!=target_node):raise TaskRefused('Job conflict')
                return job
            if db.execute('SELECT COUNT(*) FROM neural_jobs').fetchone()[0]>=4096:raise TaskRefused('History full')
            lease=self.planner.reserve(p['backend'],ram,authorized=True,seconds=120,target_node=target_node)
            db.execute('INSERT INTO reservations VALUES (?,?,?,?,?,?)',(lease.token,lease.node,lease.backend,lease.ram,lease.deadline,self.epoch))
            db.execute('INSERT INTO neural_jobs VALUES (?,?,?,?,?,?,NULL)',(jid,lease.token,lease.node,self.pins[lease.node],request,'prepared'))
            return self._job(db,jid)

    def get(self,jid):
        if not hex_id(jid):raise TaskRefused('Invalid job identity')
        with self.lock,self._transaction() as db:return self._job(db,jid)

    def cancel_prepared(self,jid,*,authorized=False):
        """Only undispatched tasks can release without a terminal worker receipt."""
        if authorized is not True or not hex_id(jid):raise TaskRefused('Unapproved cancellation')
        with self.lock,self._transaction() as db:
            self._load(db);j=self._job(db,jid)
            if j is None or j['state']!='prepared':raise TaskRefused('Task may have executed')
            lease=self.planner.leases.get(j['token'])
            if lease is None or lease.node!=j['node']:raise TaskRefused('Missing reservation')
            db.execute("UPDATE neural_jobs SET state='cancelled' WHERE id=?",(jid,))
            db.execute('DELETE FROM reservations WHERE token=?',(j['token'],))
            return self._job(db,jid)

    def dispatch(self,jid,p,session):
        with self.lock,self._transaction() as db:
            self._load(db);j=self._job(db,jid)
            if j is None or j['state']!='prepared' or j['request']!=validate(p) or session.peer_sha256!=j['pin']:raise TaskRefused('Dispatch refused')
            lease=self.planner.leases.get(j['token'])
            if lease is None or lease.node!=j['node'] or self.planner.clock()>=lease.deadline:raise TaskRefused('Expired reservation')
            db.execute("UPDATE neural_jobs SET state='dispatched' WHERE id=?",(jid,))
        return j

    def finish(self,jid,p,reply):
        with self.lock,self._transaction() as db:
            self._load(db);j=self._job(db,jid)
            if j is None or j['state'] not in ('dispatched','completed') or j['request']!=validate(p) or not isinstance(reply,dict) or set(reply)!={'token','request','state','result','signature'} or reply['token']!=j['token'] or reply['request']!=j['request'] or reply['state']!='completed':raise TaskRefused('Unexpected reply')
            result=checked(reply['result'],p)
            sig=sign_receipt(receipt(j['node'],j['token'],j['request'],result),self.keys[j['node']])
            if not hex_id(reply['signature'],64) or not hmac.compare_digest(sig,reply['signature']):raise TaskRefused('Bad result authentication')
            if j['state']=='completed':
                if j['result']!=result:raise TaskRefused('Conflicting terminal result')
                return result
            lease=self.planner.leases.get(j['token'])
            if lease is None or lease.node!=j['node']:raise TaskRefused('Missing reservation')
            db.execute("UPDATE neural_jobs SET state='completed',result=? WHERE id=?",(wire(result).decode('ascii'),jid))
            db.execute('DELETE FROM reservations WHERE token=?',(j['token'],))
            return result

    def run(self,jid,p,connect,*,authorized=False,attempts=5,pause=time.sleep):
        """Reconnect only to the same pinned node. After dispatch, recovery only."""
        if authorized is not True or type(attempts) is not int or not 1<=attempts<=10:raise TaskRefused('Unapproved exchange')
        p=parse(wire(p));request=validate(p)
        for i in range(attempts):
            j=self.get(jid)
            if j is None or j['request']!=request:raise TaskRefused('Unknown job')
            if j['state']=='completed':return checked(j['result'],p)
            if j['state']=='cancelled':raise TaskRefused('Job cancelled')
            session=None
            try:
                session=connect(j['node'],j['pin'])
                if not isinstance(session,ResilientSession) or session.peer_sha256!=j['pin']:raise TaskRefused('Wrong peer')
                if j['state']=='prepared':
                    j=self.dispatch(jid,p,session)
                    message={'op':'execute','token':j['token'],'request':request,'payload':p}
                else:message={'op':'recover','token':j['token'],'request':request}
                session.send(wire(message));reply=parse(session.receive())
                if reply=={'token':j['token'],'request':request,'state':'pending'}:pass
                else:return self.finish(jid,p,reply)
            except ssl.SSLError:raise  # authentication failures are never retried
            except TransportFailure as exc:
                if isinstance(exc.__cause__, (ssl.SSLError, ValueError)):
                    raise
            except (ConnectionError,TimeoutError):pass
            finally:
                if isinstance(session,ResilientSession):session.close()
            if i+1<attempts:pause(min(8,2**i))
        raise TaskRefused('Recovery pending; reservation retained')

    def batch(self,jobs,connect,*,authorized=False,workers=4):
        if authorized is not True or type(workers) is not int or not 1<=workers<=8 or not isinstance(jobs,list) or not 1<=len(jobs)<=32:raise TaskRefused('Unapproved batch')
        frozen=parse(wire(jobs)); ids=[]
        for jid,p,ram in frozen:
            if not hex_id(jid) or jid in ids or type(ram) is not int or not MIB<=ram<=2**50:raise TaskRefused('Invalid batch')
            validate(p);ids.append(jid)
        # Each independent job reserves capacity before dispatch. No automatic migration.
        def work(item):
            jid,p,ram=item
            try:
                self.prepare(jid,p,ram,authorized=True)
                return {'id':jid,'result':self.run(jid,p,connect,authorized=True)}
            except (TaskRefused,NodeUnavailable,OSError):return {'id':jid,'state':'refused_or_pending'}
        with ThreadPoolExecutor(max_workers=workers) as pool:return list(pool.map(work,frozen))


def pinned_connector(endpoints,context,*,authorized=False,timeout=10):
    """Explicit static IP endpoints; no discovery, cloud provisioning or DNS lookup."""
    if authorized is not True or not isinstance(context,ssl.SSLContext) or context.protocol!=ssl.PROTOCOL_TLS_CLIENT or not context.check_hostname or context.verify_mode!=ssl.CERT_REQUIRED or context.minimum_version!=ssl.TLSVersion.TLSv1_3 or context.maximum_version!=ssl.TLSVersion.TLSv1_3 or type(timeout) is not int or not 1<=timeout<=30:raise ValueError('Unapproved TLS connector')
    targets={}
    for node,(ip,port,hostname,pin) in endpoints.items():
        address=ipaddress.ip_address(ip)
        if type(port) is not int or not 1<=port<=65535 or not isinstance(hostname,str) or not hostname or not hex_id(pin,64):raise ValueError('Invalid endpoint')
        targets[node]=(str(address),port,hostname,pin)
    def connect(node,pin):
        if node not in targets or targets[node][3]!=pin:raise TaskRefused('Unapproved endpoint')
        ip,port,hostname,_=targets[node]
        raw=socket.create_connection((ip,port),timeout=timeout)
        tls=None
        try:
            tls=context.wrap_socket(raw,server_hostname=hostname)
            return ResilientSession(tls,pin,timeout=timeout)
        except BaseException:
            if tls is not None:tls.close()
            raw.close();raise
    return connect
