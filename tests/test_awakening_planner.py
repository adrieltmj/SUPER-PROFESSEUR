import asyncio
import json
import pytest
from super_professeur.sapiens_planner import parse_plan, propose_plan
from super_professeur.sapiens import ReasoningError, execute_plan
from super_professeur.contracts import ModelResponse


def step(ident,tool,inputs,deps=()):
    return dict(id=ident,tool=tool,inputs=inputs,dependencies=list(deps))


def plan(*steps):
    return json.dumps(dict(steps=steps))


@pytest.mark.parametrize('field',['missing','method','verified'])
def test_invalid_reference(field):
    with pytest.raises(ReasoningError):
        parse_plan(plan(step('a','arithmetic',dict(operation='add',a='1',b='2')),step('b','linear',dict(a='1',b='0',c={'$ref':'a.'+field}),['a'])))


@pytest.mark.parametrize('tool,inputs,field',[('retrieve',{'topic':'math'},'topic'),('logic',{'premises':['P'],'conclusion':'P'},'entailed'),('science',{'protocol':'kinetic-energy-v1','inputs':{'mass':'1','velocity':'2'}},'results')])
def test_non_numeric_reference(tool,inputs,field):
    with pytest.raises(ReasoningError):
        parse_plan(plan(step('a',tool,inputs),step('b','linear',dict(a='1',b='0',c={'$ref':'a.'+field}),['a'])))


def test_forward_reference():
    steps=parse_plan(plan(step('b','linear',dict(a='2',b='0',c={'$ref':'a.result'}),['a']),step('a','arithmetic',dict(operation='add',a='3',b='5'))))
    assert execute_plan(steps,None)['steps'][-1]['output']['solution']=='4'


def test_conditional_output():
    steps=parse_plan(plan(step('a','linear',dict(a='0',b='0',c='0')),step('b','arithmetic',dict(operation='add',a={'$ref':'a.solution'},b='1'),['a'])))
    assert execute_plan(steps,None)['status']=='partial'


@pytest.mark.parametrize('response',[None,ModelResponse('','fake'),ModelResponse('{"steps":[]}',None),ModelResponse('{"steps":[]}',42)])
def test_invalid_provider_response(response):
    class Fake:
        async def generate(self,request): return response
    r=asyncio.run(propose_plan(Fake(),'test'))
    assert r['status']=='invalid_model_plan' and not r['executed']


def test_surrogate_text():
    with pytest.raises(ReasoningError): parse_plan(plan(step('a','retrieve',{'topic':'\ud800'})))


def test_utf8_budget():
    # A syntactically valid plan with non-ASCII data exceeding the byte limit.
    raw=plan(*[step('s'+str(i),'retrieve',{'topic':'界'*300}) for i in range(12)])
    raw=json.dumps(json.loads(raw),ensure_ascii=False,indent=4)+' '*6000
    assert len(raw)<16000<len(raw.encode())
    with pytest.raises(ReasoningError): parse_plan(raw)


def test_valid_proposal_not_executed():
    class Fake:
        async def generate(self,request): return ModelResponse(plan(step('a','arithmetic',dict(operation='add',a='1',b='2'))),'fake')
    r=asyncio.run(propose_plan(Fake(),'add 1 and 2'))
    assert r['status']=='unverified_model_plan' and not r['executed'] and not r['verified']
