import asyncio
from threading import Event
import pytest
from super_professeur import providers as p
from super_professeur.contracts import ModelRequest, ModelResponse


@pytest.mark.parametrize('text,budget',[(None,1),(42,1),('x',True),('x',1.5),('x',0),('x',4097),(' ',1)])
def test_request_types(text,budget):
    with pytest.raises(ValueError): ModelRequest(text,budget)


def test_default_off():
    assert p.configured_provider() is None


@pytest.mark.parametrize('payload',[None,{'response':'ok','done':False},{'response':'','done':True},{'response':42,'done':True}])
def test_invalid_response(payload):
    m=p.LocalModel('local',send=lambda _:payload)
    with pytest.raises(p.ProviderError): asyncio.run(m.generate(ModelRequest('test')))


def test_normal_response():
    m=p.LocalModel('local',send=lambda _:dict(response='answer',done=True))
    assert asyncio.run(m.generate(ModelRequest('test',10)))==ModelResponse('answer','ollama-local:local')


@pytest.mark.parametrize('response',[ModelResponse(None,'bad'),ModelResponse('ok',None),ModelResponse('x'*20001,'bad')])
def test_router_fallback(response):
    class Fake:
        def __init__(self,r): self.r=r
        async def generate(self,request): return self.r
    r=p.ModelRouter([Fake(response),Fake(ModelResponse('valid','fallback'))])
    assert asyncio.run(r.generate(ModelRequest('test'))).provider=='fallback'


def test_cancelled_worker_still_busy():
    started,release=Event(),Event(); calls=[]
    def send(payload):
        calls.append(payload);started.set();release.wait(3)
        return dict(response='ok',done=True)
    async def scenario():
        m=p.LocalModel('local',send=send)
        task=asyncio.create_task(m.generate(ModelRequest('first')))
        try:
            assert await asyncio.to_thread(started.wait,1)
            task.cancel()
            with pytest.raises(asyncio.CancelledError): await task
            with pytest.raises(p.ProviderError,match='busy'):
                await m.generate(ModelRequest('second'))
            assert len(calls)==1
        finally:
            release.set()
    asyncio.run(scenario())
