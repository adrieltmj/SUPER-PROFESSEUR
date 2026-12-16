import asyncio
from super_professeur.sapiens_v7_admission import AdmissionGuard
from super_professeur.sapiens_v7_titan_host import CachedProfile, profile, quota_cpus, gpu_inventory, MIB


def test_profiles_and_cache():
    assert profile(8, None).concurrent == 1
    assert profile(8, 511*MIB).concurrent == 1
    assert profile(2, 1024*MIB).concurrent == 4
    assert profile(64, 65536*MIB).concurrent == 16
    assert profile(True, -1).cpus == 1
    now = [0]; values = iter([profile(8,8192*MIB), profile(1,128*MIB)])
    c = CachedProfile(lambda: next(values), lambda: now[0])
    assert c().concurrent == 16 and c().concurrent == 16
    now[0]=3; assert c().concurrent == 1
    now[0]=6; assert c().available_ram is None


def test_cgroup_and_gpu(tmp_path):
    root=tmp_path/'cg'; child=root/'worker'; child.mkdir(parents=True)
    m=tmp_path/'membership'; m.write_text('0::/worker\n')
    (root/'cpu.max').write_text('200000 100000'); (child/'cpu.max').write_text('800000 100000')
    assert quota_cpus(root,m)==2
    (child/'cpu.max').write_text('50000 100000'); assert quota_cpus(root,m)==1
    m.write_text('0::/../escape\n'); assert quota_cpus(root,m) is None
    d=tmp_path/'drm'/'card0'/'device';d.mkdir(parents=True)
    (d/'vendor').write_text('0x1002');(d/'mem_info_vram_total').write_text('1024');(d/'mem_info_vram_used').write_text('256')
    assert gpu_inventory(tmp_path/'drm')==[{'vendor':'0x1002','vram_total_bytes':1024,'vram_available_bytes':768}]
    (d/'mem_info_vram_used').write_text('2048'); assert gpu_inventory(tmp_path/'drm')[0]['vram_available_bytes'] is None


def test_admission_and_release():
    async def scenario():
        entered=asyncio.Event(); release=asyncio.Event(); current=[profile(2,1024*MIB)]
        async def app(scope,receive,send):
            await receive(); entered.set(); await release.wait()
            await send({'type':'http.response.start','status':200,'headers':[]})
            await send({'type':'http.response.body','body':b'ok'})
        guard=AdmissionGuard(app,profiles=lambda:current[0])
        async def call(ip='127.0.0.1',headers=(),query=b''):
            sent=[]
            async def receive():return {'type':'http.request','body':b'', 'more_body':False}
            async def send(m):sent.append(m)
            await guard({'type':'http','method':'GET','headers':list(headers),'client':(ip,1),'query_string':query},receive,send)
            return sent[0]['status']
        first=asyncio.create_task(call());await entered.wait()
        second=asyncio.create_task(call());await asyncio.sleep(0)
        assert guard.active==2
        assert await call('::ffff:127.0.0.1')==503
        current[0]=profile(1,None);assert await call('127.0.0.2')==503
        assert await call(headers=[(b'authorization',b'a'),(b'Authorization',b'b')])==400
        assert await call(headers=[(b'x',b'a'*16384)])==431
        assert await call(query=b'x'*4097)==414
        second.cancel()
        try:await second
        except asyncio.CancelledError:pass
        assert guard.active==1
        release.set();assert await first==200
        assert guard.active==0 and not guard.peers
        assert await call()==200
    asyncio.run(scenario())


def test_authenticated_host_report_and_http_guard():
    from fastapi import FastAPI, HTTPException, Header
    from fastapi.testclient import TestClient
    from super_professeur.sapiens_v7_titan_host import build_titan_router
    calls=[]
    p=lambda:profile(4,2048*MIB)
    def current_user(authorization: str = Header(default='')):
        if authorization != 'Bearer fixture':raise HTTPException(401)
        return {'id':1}
    def limit(request, action):calls.append(action)
    app=FastAPI();app.add_middleware(AdmissionGuard,profiles=p)
    app.include_router(build_titan_router(current_user,limit,p,lambda:[]))
    c=TestClient(app)
    assert c.get('/v1/titan/resources').status_code==401 and not calls
    r=c.get('/v1/titan/resources',headers={'Authorization':'Bearer fixture'})
    assert r.status_code==200 and r.json()['host']['concurrent']==8
    assert r.json()['scope']=='server_host_not_client' and not r.json()['automatic_spend']
    assert not r.json()['gpu_runtime_enabled'] and calls==['titan_resources']
    assert r.headers['cache-control']=='no-store'


def test_admission_releases_on_application_error():
    import pytest
    async def scenario():
        async def app(scope,receive,send):raise RuntimeError('fixture')
        guard=AdmissionGuard(app,profiles=lambda:profile(1,None))
        async def receive():return {'type':'http.request','body':b''}
        async def send(m):pass
        with pytest.raises(RuntimeError):
            await guard({'type':'http','method':'GET','headers':[],'client':('127.0.0.1',1)},receive,send)
        assert guard.active==0 and not guard.peers
    asyncio.run(scenario())
