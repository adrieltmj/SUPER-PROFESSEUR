"""Challenge-bound qualification evidence; no provisioning or automatic certification."""
import hashlib
import hmac
import json
import math
import platform
import re
import sys
import secrets
import time
from pathlib import Path

from .sapiens_v7_neural_network import BACKENDS, NeuralCoordinator, hex_id, validate

# Explicit source scope; a whole-release signature is a separate requirement.
FILES = ('sapiens_v7_neural_network.py', 'sapiens_v7_neural_service.py',
         'sapiens_v7_resilient_transport.py', 'sapiens_v7_secure_transport.py',
         'sapiens_v7_physical_qualification.py', 'sapiens_v7_node_registry.py',
         'sapiens_v7_interlink.py', 'sapiens_v7_federation.py')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode('ascii')


def source_digest():
    root = Path(__file__).resolve().parent
    return hashlib.sha256(canonical({p: hashlib.sha256((root/p).read_bytes()).hexdigest() for p in FILES})).hexdigest()


def _nodes(nodes):
    if not isinstance(nodes, dict) or not 2 <= len(nodes) <= 64:
        raise ValueError('At least two enrolled nodes required')
    for name, spec in nodes.items():
        if not isinstance(name,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,48}',name) or not isinstance(spec,dict) or set(spec)!={'pin','backend','device','platform'} or not hex_id(spec['pin'],64) or spec['backend'] not in BACKENDS or type(spec['device']) is not int or not 0<=spec['device']<64 or (spec['backend']=='cpu' and spec['device']!=0) or not isinstance(spec['platform'],str) or not spec['platform'] or len(spec['platform'])>32:
            raise ValueError('Invalid enrolled node')
    if len({s['pin'] for s in nodes.values()})!=len(nodes):
        raise ValueError('Distinct certificate pins required')
    return nodes


def manifest(nodes, *, source=None):
    _nodes(nodes)
    source=source_digest() if source is None else source
    if not hex_id(source,64):raise ValueError('Invalid source digest')
    return {'campaign':secrets.token_hex(32),'source':source,'nodes':json.loads(canonical(nodes))}


def _manifest(m):
    if not isinstance(m,dict) or set(m)!={'campaign','source','nodes'} or not hex_id(m['campaign'],64) or not hex_id(m['source'],64):raise ValueError('Invalid manifest')
    return _nodes(m['nodes'])


def _signature(report,key):
    if not isinstance(key,bytes) or len(key)<32:raise ValueError('Invalid qualification key')
    return hmac.new(key,b'SAPIENS-PHYSICAL-V1\0'+canonical(report),hashlib.sha256).hexdigest()


def host_platform():
    # Native Android Python exposes this API; Termux may still report Linux.
    return 'Android' if hasattr(sys,'getandroidapilevel') else platform.system()


def collect(m,node,key,*,authorized=False):
    """Actual bounded local tensor operation on explicitly selected device, no model loading."""
    if authorized is not True:raise PermissionError('Explicit local qualification authorization required')
    spec=_manifest(m)[node]
    if source_digest()!=m['source'] or host_platform()!=spec['platform']:
        raise ValueError('Local source or platform does not match campaign')
    import torch
    backend=spec['backend']; index=spec['device']
    if backend=='cpu':target='cpu'
    elif backend in ('cuda','rocm'):
        if bool(torch.version.hip)!=(backend=='rocm') or not torch.cuda.is_available() or index>=torch.cuda.device_count():raise RuntimeError('Requested accelerator unavailable')
        target=f'cuda:{index}'
    else:
        if index!=0 or not torch.backends.mps.is_available():raise RuntimeError('MPS unavailable')
        target='mps'
    # Exact integer-representable FP32 test; synchronize by copying result to CPU.
    start=time.perf_counter_ns()
    with torch.inference_mode():
        a=torch.tensor([[1.,2.],[3.,4.]],device=target,dtype=torch.float32)
        value=(a@a).cpu().tolist()
    elapsed=time.perf_counter_ns()-start
    report={'campaign':m['campaign'],'node':node,'pin':spec['pin'],'source':source_digest(),
            'platform':host_platform(),'architecture':platform.machine(), 'torch':str(torch.__version__),
            'backend':backend,'device':index,'tensor_pass':value==[[7.,10.],[15.,22.]],'elapsed_ns':elapsed}
    return {'report':report,'signature':_signature(report,key)}


def verify_reports(m, envelopes, keys):
    """Authentication of trusted reports, not proof of physical machine identity."""
    nodes=_manifest(m)
    if not isinstance(keys,dict) or set(keys)!=set(nodes) or any(not isinstance(k,bytes) or len(k)<32 for k in keys.values()) or len(set(keys.values()))!=len(keys):raise ValueError('Distinct qualification keys required')
    if not isinstance(envelopes,list) or len(envelopes)>len(nodes):raise ValueError('Invalid evidence count')
    seen=set();passed=set()
    fields={'campaign','node','pin','source','platform','architecture','torch','backend','device','tensor_pass','elapsed_ns'}
    for e in envelopes:
        if not isinstance(e,dict) or set(e)!={'report','signature'} or not isinstance(e['report'],dict) or set(e['report'])!=fields:raise ValueError('Invalid evidence envelope')
        r=e['report'];node=r['node']
        if not isinstance(node,str) or node not in nodes or node in seen or not hex_id(e['signature'],64):raise ValueError('Unknown or duplicate evidence')
        if not hmac.compare_digest(e['signature'],_signature(r,keys[node])):raise ValueError('Invalid evidence authentication')
        s=nodes[node];seen.add(node)
        if r['campaign']!=m['campaign'] or r['source']!=m['source'] or any(r[k]!=s[k] for k in ('pin','platform','backend','device')) or type(r['device']) is not int or type(r['tensor_pass']) is not bool or type(r['elapsed_ns']) is not int or r['elapsed_ns']<=0 or any(not isinstance(r[k],str) or not 1<=len(r[k])<=128 for k in ('architecture','torch')):raise ValueError('Evidence does not match campaign')
        if r['tensor_pass']:passed.add(node)
    return {'authenticated_nodes':sorted(seen),'tensor_passed':sorted(passed),'missing_or_failed':sorted(set(nodes)-passed),'all_tensor_passed':passed==set(nodes),'physical_independence_verified':False}


def network_trials(m, coordinator, connect, cases, *, authorized=False):
    """Run actual existing network path; exact outputs and observed placement, no physical attestation."""
    nodes=_manifest(m)
    if authorized is not True or not isinstance(coordinator,NeuralCoordinator) or coordinator.pins!={n:s['pin'] for n,s in nodes.items()}:raise PermissionError('Unapproved qualification coordinator')
    if not isinstance(cases,list) or not 2<=len(cases)<=32:raise ValueError('Invalid trial count')
    jobs=[];expected={}
    for c in cases:
        if not isinstance(c,dict) or set(c)!={'id','payload','ram','expected'} or not hex_id(c['id']) or c['id'] in expected or not isinstance(c['expected'],str) or not c['expected'].strip() or len(c['expected'])>20000 or type(c['ram']) is not int or not 1024**2<=c['ram']<=2**50:raise ValueError('Invalid trial')
        validate(c['payload']);expected[c['id']]=c['expected'];jobs.append((c['id'],c['payload'],c['ram']))
        if coordinator.get(c['id']) is not None:raise ValueError('Fresh trial IDs required')
    start=time.perf_counter_ns();records=coordinator.batch(jobs,connect,authorized=True,workers=min(8,len(jobs)));elapsed=time.perf_counter_ns()-start
    details=[];used=set()
    for job,record in zip(jobs,records,strict=True):
        jid,p,_=job;stored=coordinator.get(jid);node=None if stored is None else stored['node']
        ok=bool(stored and stored['state']=='completed' and 'result' in record and stored['result']==record['result'] and record['result']['text'].strip()==expected[jid] and nodes[node]['backend']==p['backend'] and nodes[node]['device']==p['device'])
        if ok:used.add(node)
        details.append({'id':jid,'node':node,'passed':ok})
    return {'campaign':m['campaign'],'trials':details,'elapsed_ns':elapsed,'nodes_passed':sorted(used),'all_trials_passed':all(d['passed'] for d in details) and used==set(nodes),'physical_independence_verified':False}


def targeted_trials(m, coordinator, connect, cases, *, refresh, authorized=False, workers=4):
    """Fresh explicitly placed trials; three distinct prompts per enrolled node.

    refresh(node) is a trusted operator callback returning (slots, available_ram).
    No capacity observation is inferred from successful TLS or a signed tensor report.
    """
    from concurrent.futures import ThreadPoolExecutor
    from .sapiens_v7_federation import TaskRefused
    from .sapiens_v7_node_registry import NodeUnavailable
    nodes = _manifest(m)
    if (authorized is not True or not isinstance(coordinator, NeuralCoordinator)
            or coordinator.pins != {n:s['pin'] for n,s in nodes.items()} or not callable(refresh)):
        raise PermissionError('Unapproved qualification coordinator')
    if type(workers) is not int or not 1 <= workers <= 8:
        raise ValueError('Invalid parallelism')
    if not isinstance(cases, list) or not 3*len(nodes) <= len(cases) <= 16*len(nodes):
        raise ValueError('Insufficient or excessive trial coverage')
    cases = json.loads(canonical(cases))
    groups = {n: [] for n in nodes}; seen = set()
    for c in cases:
        if (not isinstance(c,dict) or set(c)!={'id','node','payload','ram','expected'}
                or not hex_id(c['id']) or c['id'] in seen or not isinstance(c['node'],str) or c['node'] not in nodes
                or not isinstance(c['expected'],str) or not c['expected'].strip() or len(c['expected'])>20000
                or type(c['ram']) is not int or not 1024**2<=c['ram']<=2**50):
            raise ValueError('Invalid targeted trial')
        p=c['payload']; validate(p); s=nodes[c['node']]
        if p['backend']!=s['backend'] or p['device']!=s['device'] or coordinator.get(c['id']) is not None:
            raise ValueError('Trial target mismatch or reused identity')
        seen.add(c['id']); groups[c['node']].append(c)
    if any(not 3<=len(g)<=16 or len({c['payload']['instruction'] for c in g})!=len(g) for g in groups.values()):
        raise ValueError('Each node requires three to sixteen distinct prompts')
    def run_node(item):
        name, group=item; details=[]
        for c in group:
            start=time.perf_counter_ns(); jid=c['id']; p=c['payload']
            try:
                slots,ram=refresh(name)
                coordinator.observe(name,[nodes[name]['backend']],slots,ram)
                coordinator.prepare(jid,p,c['ram'],authorized=True,target_node=name)
                result=coordinator.run(jid,p,connect,authorized=True)
                job=coordinator.get(jid)
                passed=(job['node']==name and job['state']=='completed' and job['result']==result
                        and result['text'].strip()==c['expected'].strip())
                state='passed' if passed else 'wrong_result'
            except (TaskRefused,NodeUnavailable,OSError):
                job=coordinator.get(jid)
                state='pending' if job and job['state']=='dispatched' else 'refused'
            details.append({'id':jid,'state':state,'elapsed_ns':max(1,time.perf_counter_ns()-start)})
        times=sorted(d['elapsed_ns'] for d in details if d['state']=='passed')
        return name,{'trials':details,'passed':len(times),'total':len(details),
                     'median_ns':None if not times else (times[(len(times)-1)//2]+times[len(times)//2])//2,
                     'p95_ns':None if not times else times[math.ceil(.95*len(times))-1]}
    start=time.perf_counter_ns()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results=dict(pool.map(run_node,groups.items()))
    return {'campaign':m['campaign'],'source':m['source'],'nodes':results,
            'elapsed_ns':max(1,time.perf_counter_ns()-start),
            'all_trials_passed':all(r['passed']==r['total'] for r in results.values()),
            'physical_independence_verified':False,
            'latency_scope':'end_to_end_including_admission_and_recovery'}
