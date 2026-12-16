import subprocess
import sys
import threading
import time
import pytest
from super_professeur.sapiens_v7_mobile import MobileState, ThermalUnavailable
from super_professeur.sapiens_v7_thermal_guard import ThermalGuard, monitor
from super_professeur import sapiens_v7_transport_worker as transport


def state(temp=50, battery=33, charge=80):
    return MobileState(True,temp,battery,charge,False)


def test_cooldown_requires_normal_observations():
    now=[0];current=[state(81)]
    g=ThermalGuard(lambda:current[0],lambda:now[0])
    with pytest.raises(ThermalUnavailable):g.check()
    current[0]=state(65)
    with pytest.raises(ThermalUnavailable):g.check()
    now[0]=9
    with pytest.raises(ThermalUnavailable):g.check()
    current[0]=state(72);now[0]=12
    with pytest.raises(ThermalUnavailable):g.check()
    current[0]=state(65)
    with pytest.raises(ThermalUnavailable):g.check()
    now[0]=22
    assert g.check()['state']=='normal'


def test_missing_sensor_never_releases_trip():
    current=[MobileState(False,85,None,None,None)];now=[0]
    g=ThermalGuard(lambda:current[0],lambda:now[0])
    with pytest.raises(ThermalUnavailable):g.check()
    current[0]=MobileState(False,None,None,None,None);now[0]=100
    with pytest.raises(ThermalUnavailable):g.check()


def test_probe_error_refused():
    def fail():raise OSError('fixture')
    g=ThermalGuard(fail)
    with pytest.raises(ThermalUnavailable,match='probe failed'):g.check()
    assert g.tripped


def test_monitor_interrupts_real_child_and_reaps():
    current=[state()];g=ThermalGuard(lambda:current[0]);ready=threading.Event()
    p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(20)'])
    def trip():current[0]=state(82);ready.set()
    t=threading.Timer(.1,trip);t.start()
    try:
        with pytest.raises(ThermalUnavailable,match='interrupted'):
            with monitor(p.kill,g,interval=.02):p.wait(3)
        assert ready.is_set() and p.returncode!=0 and g.tripped
    finally:
        t.join()
        if p.poll() is None:p.kill()
        p.wait(3)


def test_transport_stops_on_thermal_limit(monkeypatch):
    import super_professeur.sapiens_v7_thermal_guard as thermal
    current=[state()];g=ThermalGuard(lambda:current[0]);monkeypatch.setattr(transport,'THERMAL_GUARD',g)
    monkeypatch.setattr(thermal,'THERMAL_GUARD',g)
    monkeypatch.setattr(transport,'monitor',lambda kill:monitor(kill,g,.02))
    t=threading.Timer(.1,lambda:current.__setitem__(0,state(82)));t.start()
    try:
        with pytest.raises(transport.WorkerFailure,match='thermal'):
            transport._invoke([sys.executable,'-c','import time;time.sleep(20)'],b'',3)
        assert g.tripped
    finally:t.join()


def test_monitor_rechecks_at_completion():
    current=[state()];g=ThermalGuard(lambda:current[0]);kills=[]
    with pytest.raises(ThermalUnavailable):
        with monitor(lambda:kills.append(True),g):current[0]=state(82)
    assert not kills and g.tripped
