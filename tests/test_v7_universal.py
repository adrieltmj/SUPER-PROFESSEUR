import pytest
from super_professeur.sapiens_v7_windows import windows_lease, WindowsLeaseError, MUTEX_NAME
from super_professeur.sapiens_v7_gpu_plan import gpu_preflight
from super_professeur.sapiens_resources import CPU_PARAMETERS

MODEL = next(iter(CPU_PARAMETERS))
GIB = 1024**3


class FakeWin32:
    def __init__(self, result=0, handle=42, release=True):
        self.result, self.handle, self.release, self.calls = result, handle, release, []
    def CreateMutexW(self, security, owner, name):
        assert (security, owner, name) == (None, False, MUTEX_NAME)
        self.calls.append('create'); return self.handle
    def WaitForSingleObject(self, handle, timeout):
        assert handle == self.handle and timeout == 0
        self.calls.append('wait'); return self.result
    def ReleaseMutex(self, handle):
        self.calls.append('release'); return self.release
    def CloseHandle(self, handle):
        self.calls.append('close'); return True


@pytest.mark.parametrize('result', [0, 0x80])
def test_windows_acquire_and_abandoned(result):
    api=FakeWin32(result)
    with pytest.raises(ValueError):
        with windows_lease(api):raise ValueError('fixture')
    assert api.calls==['create','wait','release','close']


@pytest.mark.parametrize('result', [0x102, 0xffffffff])
def test_windows_refuse_and_close(result):
    api=FakeWin32(result)
    with pytest.raises(WindowsLeaseError):
        with windows_lease(api):pytest.fail('unexpected ownership')
    assert api.calls==['create','wait','close']


def test_windows_failed_creation_and_release():
    api=FakeWin32(handle=0)
    with pytest.raises(WindowsLeaseError):
        with windows_lease(api):pass
    assert api.calls==['create']
    api=FakeWin32(release=False)
    with pytest.raises(WindowsLeaseError):
        with windows_lease(api):pass
    assert api.calls[-2:]==['release','close']


def test_gpu_estimates_never_pool_or_enable():
    def card(n):return {'vram_total_bytes':n,'vram_available_bytes':n}
    p=gpu_preflight(MODEL,[card(GIB),card(GIB),card(8*GIB),{},card(-1)])
    assert p['memory_candidates']==[2]
    assert p['cards'][3]['status']==p['cards'][4]['status']=='unknown_memory'
    assert not p['vram_pooled'] and p['selected_device'] is None and not p['gpu_runtime_enabled']
    assert gpu_preflight(MODEL,[])['memory_candidates']==[]
    for model,bits in [('unknown',16),(MODEL,3),(MODEL,True)]:
        with pytest.raises(ValueError):gpu_preflight(model,[],bits)


def test_gpu_endpoint_requires_auth_and_does_not_start():
    from fastapi import FastAPI, Header, HTTPException
    from fastapi.testclient import TestClient
    from super_professeur.sapiens_v7_titan_host import build_titan_router, profile
    def user(authorization: str=Header(default='')):
        if authorization!='Bearer fixture':raise HTTPException(401)
        return {'id':1}
    calls=[];app=FastAPI()
    app.include_router(build_titan_router(user,lambda r,a:calls.append(a),lambda:profile(1,None),lambda:[]))
    c=TestClient(app);url='/v1/titan/gpu/preflight';auth={'Authorization':'Bearer fixture'}
    assert c.get(url,params={'model':MODEL}).status_code==401
    r=c.get(url,params={'model':MODEL},headers=auth)
    assert r.status_code==200 and r.json()['selected_device'] is None
    assert calls==['titan_gpu_preflight']
    assert c.get(url,params={'model':'unknown'},headers=auth).status_code==422
