import pytest
from super_professeur.sapiens_v7_corrective_retention import Retention
A,B,C,D,E = [x*64 for x in 'abcde']
ROWS = [dict(id=str(i),split='feedback') for i in range(3)]
def gate(): return Retention(ROWS,lambda r,o:o=='yes',A,E,2)
def report(g, adapter=A, outputs=('yes','no','no'), base=E):
    return dict(adapter_sha256=adapter,base_sha256=base,suite_sha256=g.suite,records=[dict(id=r['id'],completed=True,output=o) for r,o in zip(ROWS,outputs)])
def test_baseline():
    g=gate(); assert g.observe(report(g))['protected']==1
def test_gain():
    g=gate(); g.observe(report(g)); assert g.observe(report(g,B,('yes','yes','no')))['protected']==2
def test_regression():
    g=gate(); g.observe(report(g)); r=g.observe(report(g,B,('no','yes','yes'))); assert not r['accepted'] and r['lost']==['0'] and r['restore_required']
    with pytest.raises(ValueError): g.observe(report(g,C))
    g.acknowledge_restore(A,E,True); assert not g.manifest()['restore_pending']
@pytest.mark.parametrize('adapter,base,reset',[(B,E,True),(A,B,True),(A,E,False)])
def test_bad_restore(adapter,base,reset):
    g=gate(); g.observe(report(g)); g.observe(report(g,B));
    with pytest.raises(ValueError): g.acknowledge_restore(adapter,base,reset)
def test_stops():
    g=gate(); g.observe(report(g)); g.observe(report(g,B)); g.acknowledge_restore(A,E,True); assert g.observe(report(g,C))['stopped']
    g.acknowledge_restore(A,E,True)
    with pytest.raises(ValueError): g.observe(report(g,D))
@pytest.mark.parametrize('field,value',[('base_sha256',B),('suite_sha256',B),('records',[]),('adapter_sha256','bad')])
def test_bad_report(field,value):
    g=gate(); r=report(g); r[field]=value
    with pytest.raises(ValueError): g.observe(r)
def test_same_adapter():
    g=gate(); g.observe(report(g));
    with pytest.raises(ValueError): g.observe(report(g,A,('yes','yes','no')))
def test_new_skill_protected():
    g=gate(); g.observe(report(g)); g.observe(report(g,B,('yes','yes','no'))); assert g.observe(report(g,C,('yes','no','yes')))['lost']==['1']
def test_no_fake_claim():
    g=gate(); g.observe(report(g)); assert not g.manifest()['neural_retention_verified']
