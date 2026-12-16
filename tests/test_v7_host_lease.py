import os
from pathlib import Path
import subprocess
import sys
import pytest
from super_professeur.sapiens_v7_host_lease import host_lease, HostLeaseUnavailable

pytestmark = pytest.mark.skipif(os.name != 'posix', reason='POSIX lock qualification')

CHILD = '''import sys,time
from super_professeur.sapiens_v7_host_lease import host_lease
with host_lease(sys.argv[1]):
    print('locked',flush=True)
    time.sleep(30)
'''


def test_competing_process_and_abrupt_exit(tmp_path):
    root = tmp_path/'lock'
    p = subprocess.Popen([sys.executable,'-c',CHILD,str(root)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    try:
        # Timeout-bounded readiness instead of a potentially blocking readline.
        import select
        assert select.select([p.stdout],[],[],5)[0]
        assert p.stdout.readline().strip()=='locked'
        with pytest.raises(HostLeaseUnavailable):
            with host_lease(root):pytest.fail('second owner')
        p.kill();p.wait(5)
        with host_lease(root):pass
        assert (root/'compute.lock').is_file()
    finally:
        if p.poll() is None:p.kill()
        p.communicate(timeout=5)


def test_nested_and_exception_release(tmp_path):
    root=tmp_path/'lock'
    with pytest.raises(ValueError):
        with host_lease(root):
            with pytest.raises(HostLeaseUnavailable):
                with host_lease(root):pytest.fail('second owner')
            raise ValueError('fixture')
    with host_lease(root):pass


def test_unsafe_directory(tmp_path):
    root=tmp_path/'unsafe';root.mkdir(mode=0o755);root.chmod(0o755)
    with pytest.raises(HostLeaseUnavailable):
        with host_lease(root):pytest.fail('unsafe directory')
    target=tmp_path/'private';target.mkdir(mode=0o700)
    link=tmp_path/'link';link.symlink_to(target,target_is_directory=True)
    with pytest.raises(HostLeaseUnavailable):
        with host_lease(link):pytest.fail('symlink directory')


def test_unsafe_file(tmp_path):
    root=tmp_path/'lock';root.mkdir(mode=0o700)
    target=tmp_path/'data';target.write_text('untouched')
    lock=root/'compute.lock';lock.symlink_to(target)
    with pytest.raises(HostLeaseUnavailable):
        with host_lease(root):pytest.fail('symlink file')
    assert target.read_text()=='untouched'
    lock.unlink();lock.touch(mode=0o600);os.link(lock,root/'second')
    with pytest.raises(HostLeaseUnavailable):
        with host_lease(root):pytest.fail('hardlinked file')


def test_all_production_child_paths_use_shared_lease():
    import inspect
    from super_professeur import sapiens_v7_cpu_worker, sapiens_v7_transport_worker, sapiens_v7_warm_cpu
    for fn in (sapiens_v7_cpu_worker.main,sapiens_v7_transport_worker.main,sapiens_v7_warm_cpu.warm_child):
        assert 'host_lease()' in inspect.getsource(fn)
