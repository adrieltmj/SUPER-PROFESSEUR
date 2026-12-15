import pytest
from super_professeur.titan_compute import Queue,choose_workers,GIB
from super_professeur.storage import Store

def task(x="4"):
    return {"tool":"linear-system","inputs":{"matrix":[["2"]],"vector":[x]}}

def test_policy():
    assert choose_workers({"cpu_budget":8,"available_ram_bytes":4*GIB},4)==4
    assert choose_workers({"cpu_budget":8,"available_ram_bytes":None},4)==1
    assert choose_workers({"cpu_budget":8,"available_ram_bytes":0},4)==0
    assert choose_workers({"cpu_budget":1,"available_ram_bytes":8*GIB},4)==1

@pytest.fixture
def queue(tmp_path):
    s=Store(str(tmp_path/"titan.db"));s.initialize()
    q=Queue(s,probe=lambda:{"cpu_budget":1,"available_ram_bytes":2*GIB});q.initialize()
    return q

def test_resume(queue):
    ident=queue.submit([task(),task("6"),task("bad")])
    with pytest.raises(ValueError):queue.run(ident)
    assert queue.run(ident,allow_compute=True)["saved"]==1
    assert queue.status(ident)["completed"]==1
    restarted=Queue(queue.store,probe=queue.probe);restarted.initialize()
    restarted.run(ident,allow_compute=True)
    restarted.run(ident,allow_compute=True)
    r=restarted.status(ident)
    assert r["status"]=="completed_with_errors" and r["failed"]==1
    assert r["results"][0]["result"]["particular_solution"]==["2"]
    assert r["results"][1]["result"]["particular_solution"]==["3"]
    assert restarted.run(ident,allow_compute=True)["status"]=="already_completed"
    assert restarted.delete(ident)

def test_parallel(queue):
    queue.probe=lambda:{"cpu_budget":2,"available_ram_bytes":4*GIB}
    ident=queue.submit([task(),task("6")])
    assert queue.run(ident,allow_compute=True)["workers"]==2
    assert queue.status(ident)["completed"]==2

def test_fencing_and_integrity(queue):
    ident=queue.submit([task()])
    with queue.store.connect() as db:
        db.execute("UPDATE titan_jobs SET lease='other',expires=? WHERE id=?",(int(queue.clock())+100,ident))
    assert queue.run(ident,allow_compute=True)["status"]=="busy"
    with queue.store.connect() as db:
        db.execute("UPDATE titan_jobs SET expires=0 WHERE id=?",(ident,))
    queue.run(ident,allow_compute=True)
    with queue.store.connect() as db:
        db.execute("UPDATE titan_results SET checksum='bad' WHERE job_id=?",(ident,))
    with pytest.raises(RuntimeError):queue.status(ident)

def test_allowlist(queue):
    with pytest.raises(ValueError):queue.submit([{"tool":"shell","inputs":{}}])
    with pytest.raises(ValueError):queue.submit([task()]*33)
