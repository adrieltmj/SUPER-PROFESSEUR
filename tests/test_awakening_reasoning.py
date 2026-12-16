import pytest
from super_professeur import sapiens as s
from super_professeur.sapiens_verify import verified


@pytest.mark.parametrize('plan',[None, {}, [None], [s.Step(42,'linear',{})], [s.Step('a',[] ,{})], [s.Step('a','linear',[],())], [s.Step('a','linear',{},None)], [s.Step('a','linear',{},'b')], [s.Step('a','linear',{},([],))]])
def test_malformed_plan(plan):
    with pytest.raises(s.ReasoningError): s.execute_plan(plan,None)


def test_broad_input():
    r=s.execute_plan([s.Step('a','statistics',{'values':['1']*1024})],None)
    assert r['status']=='partial' and 'node budget' in r['steps'][0]['output']['reason']


def test_missing_retrieval_backend():
    r=s.execute_plan([s.Step('a','retrieve',{'topic':'energy'})],None)
    assert r['status']=='partial' and r['steps'][0]['output']['status']=='failed'


@pytest.mark.parametrize('output',[None, [], {'result':'3'}])
def test_unverified_result_blocks(monkeypatch,output):
    monkeypatch.setattr(s,'execute_tool',lambda *args:output)
    monkeypatch.setattr(s,'cross_check',lambda *args:{'status':'not_checked'})
    r=s.execute_plan([s.Step('a','arithmetic',{'operation':'add','a':'1','b':'2'}),s.Step('b','linear',{},('a',))],None)
    assert r['status']=='partial' and r['steps'][0]['output']['status']=='failed' and r['steps'][1]['output']['status']=='blocked'


@pytest.mark.parametrize('field,value',[('entailed',1),('premises_satisfiable',1),('satisfying_assignments',True),('assignments_checked',2.0)])
def test_logic_result_types(field,value):
    inputs={'premises':['P'],'conclusion':'P'}
    output=s.logic_entailment(**inputs); output[field]=value
    assert verified('logic',inputs,output)['status']=='mismatch'


def test_verified_chain():
    r=s.execute_plan([s.Step('b','linear',{'a':'2','b':'0','c':{'$ref':'a.result'}},('a',)),s.Step('a','arithmetic',{'operation':'add','a':'3','b':'5'})],None)
    assert r['status']=='completed' and r['steps'][1]['output']['solution']=='4'
    assert all(step['verification']['status']=='verified' for step in r['steps'])


def test_corrupt_calculation():
    assert verified('arithmetic',{'operation':'add','a':'1','b':'2'},{'result':'4'})['status']=='mismatch'
