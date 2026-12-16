import pytest
from super_professeur.sapiens_v7_mobile import MobileState, read_state, policy, require_thermal_admission, ThermalUnavailable


def test_sysfs_fixture_units_and_filtering(tmp_path):
    thermal=tmp_path/'thermal';power=tmp_path/'power';thermal.mkdir();power.mkdir()
    for i,kind,temp in [(0,'cpu-0','71000'),(1,'gpu','76000'),(2,'skin','90000'),(3,'soc','99999999')]:
        z=thermal/f'thermal_zone{i}';z.mkdir();(z/'type').write_text(kind);(z/'temp').write_text(temp)
    b=power/'battery';b.mkdir()
    for k,v in {'type':'Battery','temp':'385','capacity':'50','status':'Discharging'}.items():(b/k).write_text(v)
    s=read_state(thermal,power,android=True)
    assert s==MobileState(True,76,38.5,50,False)
    assert policy(s)['state']=='constrained'
    assert not policy(s)['allow_warm_reuse']


def test_missing_mobile_telemetry_fails_closed(tmp_path):
    s=read_state(tmp_path/'missing',tmp_path/'missing',android=True)
    assert policy(s)['reasons']==['mobile_telemetry_unknown']
    with pytest.raises(ThermalUnavailable):require_thermal_admission(lambda:s)
    assert policy(MobileState(False,None,None,None,None))['allow_compute']


@pytest.mark.parametrize('state', [MobileState(True,80,35,80,True),MobileState(True,60,42,80,True),MobileState(True,60,35,10,False),MobileState(True,60,35,10,None)])
def test_thermal_and_battery_admission(state):
    with pytest.raises(ThermalUnavailable):require_thermal_admission(lambda:state)


def test_normal_and_constrained():
    assert policy(MobileState(True,60,34,10,True))['allow_warm_reuse']
    assert policy(MobileState(True,70,34,80,False))['state']=='constrained'
    assert policy(MobileState(True,60,34,20,False))['state']=='constrained'
    assert not policy(MobileState(False,None,None,None,None))['native_android_acceleration']


def test_authenticated_mobile_endpoint():
    from fastapi import FastAPI, Header, HTTPException
    from fastapi.testclient import TestClient
    from super_professeur.sapiens_v7_titan_host import build_titan_router, profile
    def user(authorization:str=Header(default='')):
        if authorization!='Bearer fixture':raise HTTPException(401)
        return {'id':1}
    calls=[];app=FastAPI()
    app.include_router(build_titan_router(user,lambda r,a:calls.append(a),lambda:profile(1,None),lambda:[]))
    c=TestClient(app);url='/v1/titan/mobile/status'
    assert c.get(url).status_code==401
    r=c.get(url,headers={'Authorization':'Bearer fixture'})
    assert r.status_code==200 and r.json()['scope']=='server_host_not_client'
    assert r.json()['continuous_monitoring'] is False and calls==['titan_mobile_status']


def test_child_admission_is_wired():
    import inspect
    from super_professeur.sapiens_v7_host_lease import host_lease
    from super_professeur.sapiens_v7_warm_cpu import _warm_child
    assert 'require_thermal_admission()' in inspect.getsource(host_lease)
    assert inspect.getsource(_warm_child).count('require_thermal_admission()')==2
