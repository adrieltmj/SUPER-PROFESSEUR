import os
import sqlite3
import subprocess
import sys
import pytest
from super_professeur.sapiens_v7_shared_thermal import SharedThermalGuard, cpu_thread_budget
from super_professeur.sapiens_v7_mobile import MobileState, ThermalUnavailable, policy

pytestmark = pytest.mark.skipif(os.name != 'posix', reason='POSIX shared state')


def state(temp=50):
    return MobileState(True,temp,33,80,False)


def test_shared_across_instances_and_restart(tmp_path):
    root=tmp_path/'state'; now=[100]; current=[state(82)]
    def guard(boot='boot1'):
        return SharedThermalGuard(root,boot,lambda:current[0],lambda:now[0])
    with pytest.raises(ThermalUnavailable):guard().check()
    current[0]=state()
    with pytest.raises(ThermalUnavailable):guard().check()
    now[0]=111
    with pytest.raises(ThermalUnavailable):guard('boot2').check()
    now[0]=121
    assert guard('boot2').check()['state']=='normal'


def test_real_process_trip_persists(tmp_path):
    root=tmp_path/'state'
    code='''import sys
from super_professeur.sapiens_v7_shared_thermal import SharedThermalGuard
from super_professeur.sapiens_v7_mobile import MobileState,ThermalUnavailable
try: SharedThermalGuard(sys.argv[1], 'boot', lambda:MobileState(True,85,33,80,False),lambda:100).check()
except ThermalUnavailable: sys.exit(7)
'''
    r=subprocess.run([sys.executable,'-c',code,str(root)],capture_output=True,timeout=5)
    assert r.returncode==7, r.stderr
    g=SharedThermalGuard(root,'boot',lambda:state(),lambda:111)
    with pytest.raises(ThermalUnavailable,match='Cooling'):g.check()
    g.clock=lambda:121
    assert g.check()['state']=='normal'


def test_corrupt_and_unsafe_state_fail_closed(tmp_path):
    root=tmp_path/'state'; g=SharedThermalGuard(root,'boot',lambda:state())
    g.check()
    with sqlite3.connect(root/'thermal.sqlite3') as db:
        db.execute("UPDATE cooling SET required='[\"unknown\"]'")
    with pytest.raises(ThermalUnavailable,match='Shared thermal'):g.check()
    root.chmod(0o755)
    with pytest.raises(ThermalUnavailable):g.check()


def test_busy_database_refuses_compute(tmp_path):
    root=tmp_path/'state';g=SharedThermalGuard(root,'boot',lambda:state())
    g.check()
    with sqlite3.connect(root/'thermal.sqlite3',isolation_level=None) as db:
        db.execute('BEGIN IMMEDIATE')
        try:
            with pytest.raises(ThermalUnavailable,match='Shared thermal'):g.check()
        finally:db.rollback()


def test_clock_rollback_resets_cooling(tmp_path):
    current=[state(82)];now=[100]
    g=SharedThermalGuard(tmp_path/'state','boot',lambda:current[0],lambda:now[0])
    with pytest.raises(ThermalUnavailable):g.check()
    current[0]=state()
    with pytest.raises(ThermalUnavailable):g.check()
    now[0]=50
    with pytest.raises(ThermalUnavailable):g.check()
    now[0]=60
    assert g.check()['state']=='normal'


def test_cpu_budget():
    assert cpu_thread_budget(8,policy(state()))==2
    assert cpu_thread_budget(1,policy(state()))==1
    assert cpu_thread_budget(8,policy(state(72)))==1
