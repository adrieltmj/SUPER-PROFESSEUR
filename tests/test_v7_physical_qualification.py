import platform
import pytest
from super_professeur.sapiens_v7_physical_qualification import manifest, collect, verify_reports, network_trials, _signature, source_digest
from super_professeur.sapiens_v7_neural_network import NeuralCoordinator
from super_professeur.sapiens_v7_node_registry import MIB
from test_v7_neural_network import P, local, result, KEY
from test_v7_secure_transport import credentials, fingerprint

KEYS={'a':KEY,'b':b'b'*32}

def nodes():
    return {n:{'pin':n*64,'backend':'cpu','device':0,'platform':platform.system()} for n in ('a','b')}

def test_real_cpu_probe_and_partial_evidence():
    m=manifest(nodes());a=collect(m,'a',KEYS['a'],authorized=True)
    r=verify_reports(m,[a],KEYS)
    assert r['tensor_passed']==['a'] and not r['all_tensor_passed'] and not r['physical_independence_verified']
    assert a['report']['source']==source_digest() and a['report']['elapsed_ns']>0

def test_authentication_and_duplicate_report():
    m=manifest(nodes());a=collect(m,'a',KEYS['a'],authorized=True)
    with pytest.raises(ValueError):verify_reports(m,[a,a],KEYS)
    with pytest.raises(ValueError):verify_reports(m,[{**a,'report':{**a['report'],'elapsed_ns':1}}],KEYS)
    with pytest.raises(ValueError):verify_reports(m,[a],{'a':KEYS['a'],'b':KEYS['a']})

def test_wrong_campaign_and_source_even_signed():
    m=manifest(nodes());a=collect(m,'a',KEYS['a'],authorized=True)
    for patch in ({'source':'0'*64},{'campaign':'0'*64},{'device':True},{'backend':'cuda'}):
        r={**a['report'],**patch}
        with pytest.raises(ValueError):verify_reports(m,[{'report':r,'signature':_signature(r,KEYS['a'])}],KEYS)

def test_distinct_logical_nodes_not_physical_proof():
    m=manifest(nodes());ev=[collect(m,n,KEYS[n],authorized=True) for n in nodes()]
    r=verify_reports(m,ev,KEYS)
    assert r['all_tensor_passed'] and not r['physical_independence_verified']
    assert not verify_reports(m,[],KEYS)['all_tensor_passed']

def test_manifest_and_execution_authorization():
    n=nodes();n['b']['pin']=n['a']['pin']
    with pytest.raises(ValueError):manifest(n)
    m=manifest(nodes())
    with pytest.raises(PermissionError):collect(m,'a',KEYS['a'])
    with pytest.raises(PermissionError):network_trials(m,None,None,[],authorized=True)

def test_network_trial_requires_complete_placement(tmp_path,credentials):
    from super_professeur.sapiens_v7_neural_network import pinned_connector
    ledger,service,client,stop,thread=local(tmp_path,credentials,lambda p:result(p,'correct'))
    try:
        n=nodes();n['a']['pin']=fingerprint(credentials,'server');m=manifest(n)
        o=NeuralCoordinator(tmp_path/'coord.db',KEYS,{k:v['pin'] for k,v in n.items()},initialize=True)
        o.observe('a',['cpu'],2,4096*MIB)
        conn=pinned_connector({'a':('127.0.0.1',service.address[1],'server',n['a']['pin'])},client,authorized=True,timeout=1)
        # One actual node is deliberately missing: correct results must not imply qualification.
        cases=[{'id':str(i)*32,'payload':P,'ram':MIB,'expected':'correct'} for i in (1,2)]
        r=network_trials(m,o,conn,cases,authorized=True)
        assert all(t['passed'] for t in r['trials']) and r['nodes_passed']==['a'] and not r['all_trials_passed']
        with pytest.raises(ValueError):network_trials(m,o,conn,cases,authorized=True)
    finally:stop.set();thread.join(5)


def test_targeted_trials_refuse_missing_node_and_reused_identity(tmp_path,credentials):
    from super_professeur.sapiens_v7_physical_qualification import targeted_trials
    from super_professeur.sapiens_v7_neural_network import pinned_connector
    ledger,service,client,stop,thread=local(tmp_path,credentials,lambda p:result(p,'correct'))
    try:
        n=nodes();n['a']['pin']=fingerprint(credentials,'server');m=manifest(n)
        o=NeuralCoordinator(tmp_path/'coord.db',KEYS,{k:v['pin'] for k,v in n.items()},initialize=True)
        conn=pinned_connector({'a':('127.0.0.1',service.address[1],'server',n['a']['pin'])},client,authorized=True,timeout=1)
        cases=[{'id':str(i)*32,'node':name,'payload':{**P,'instruction':str(i)},'ram':MIB,'expected':'correct'} for i,name in enumerate(['a']*3+['b']*3,1)]
        def refresh(node):return (1,4096*MIB) if node=='a' else (0,0)
        r=targeted_trials(m,o,conn,cases,refresh=refresh,authorized=True,workers=2)
        assert r['nodes']['a']['passed']==3 and r['nodes']['b']['passed']==0 and not r['all_trials_passed']
        assert r['nodes']['a']['median_ns']>0 and r['nodes']['b']['p95_ns'] is None
        assert all(o.get(c['id']) is None for c in cases[3:])
        assert o.status()['reservations']==0
        with pytest.raises(ValueError):targeted_trials(m,o,conn,cases,refresh=refresh,authorized=True)
    finally:stop.set();thread.join(5)


def test_targeted_placement_does_not_substitute_another_node(tmp_path):
    m=manifest(nodes());o=NeuralCoordinator(tmp_path/'coord.db',KEYS,{k:v['pin'] for k,v in m['nodes'].items()},initialize=True)
    o.observe('a',['cpu'],1,4096*MIB);o.observe('b',['cpu'],1,2048*MIB)
    j=o.prepare('1'*32,P,MIB,authorized=True,target_node='b')
    assert j['node']=='b'
    from super_professeur.sapiens_v7_node_registry import NodeUnavailable
    from super_professeur.sapiens_v7_federation import TaskRefused
    with pytest.raises(NodeUnavailable):o.prepare('2'*32,P,MIB,authorized=True,target_node='b')
    with pytest.raises(TaskRefused):o.prepare('1'*32,P,MIB,authorized=True,target_node='a')
    assert o.status()['reservations']==1


def test_source_and_platform_preflight():
    m=manifest(nodes(),source='0'*64)
    with pytest.raises(ValueError):collect(m,'a',KEYS['a'],authorized=True)
    n=nodes();n['a']['platform']='OtherOS';m=manifest(n)
    with pytest.raises(ValueError):collect(m,'a',KEYS['a'],authorized=True)
