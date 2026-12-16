import pytest
from concurrent.futures import ThreadPoolExecutor
from super_professeur.athena_eternal import AthenaMemory, EMPTY_HEAD
from super_professeur.scientific_learning import LearningJournal
from super_professeur.storage import Store


@pytest.fixture
def memory(tmp_path):
    store=Store(str(tmp_path/'memory.db')); store.initialize()
    with store.connect() as db:
        db.executemany('INSERT INTO users VALUES(?,?,?,?)',[(1,'a','dummy',0),(2,'b','dummy',0)])
    m=AthenaMemory(store); m.initialize(); return m


def journal():
    j=LearningJournal(); i=j.propose('Test identity','math','agent'); return j,i


def test_persist(memory):
    j,i=journal(); receipt=memory.save(1,'lab',j.export())
    reopened=AthenaMemory(Store(memory.store.path)); reopened.initialize()
    r=reopened.load(1,'lab',receipt['head'])
    assert r['events']==j.export() and not r['training_authorized']


def test_append(memory):
    j,i=journal(); r=memory.save(1,'lab',j.export())
    j.evidence(i,'a'*64,'proof','supports')
    new=memory.save(1,'lab',j.export(),r['head'])
    assert new['appended']==1 and memory.load(1,'lab')['events']==j.export()


def test_stale(memory):
    j,i=journal(); memory.save(1,'lab',j.export())
    with pytest.raises(ValueError,match='Stale'): memory.save(1,'lab',j.export(),EMPTY_HEAD)


def test_no_rewrite(memory):
    j,i=journal(); r=memory.save(1,'lab',j.export())
    k=LearningJournal(); k.propose('Another','math','agent')
    with pytest.raises(ValueError,match='history'): memory.save(1,'lab',k.export(),r['head'])
    assert memory.load(1,'lab')['events']==j.export()


def test_no_truncate(memory):
    j,i=journal(); old=j.export(); j.evidence(i,'a'*64,'proof','supports'); r=memory.save(1,'lab',j.export())
    with pytest.raises(ValueError,match='history'): memory.save(1,'lab',old,r['head'])


def test_owner_isolation(memory):
    j,i=journal(); memory.save(1,'lab',j.export())
    with pytest.raises(LookupError): memory.load(2,'lab')
    memory.save(2,'lab',j.export()); assert memory.load(2,'lab')['events']==j.export()


def test_missing_owner(memory):
    j,i=journal()
    with pytest.raises(LookupError): memory.save(3,'lab',j.export())


def test_tamper(memory):
    j,i=journal(); memory.save(1,'lab',j.export())
    with memory.store.connect() as db: db.execute("UPDATE athena_events SET payload='{}' WHERE user_id=1")
    with pytest.raises(ValueError): memory.load(1,'lab')


def test_trusted_head(memory):
    j,i=journal(); memory.save(1,'lab',j.export())
    with pytest.raises(ValueError,match='Trusted head'): memory.load(1,'lab',EMPTY_HEAD)


def test_retry(memory):
    j,i=journal(); r=memory.save(1,'lab',j.export())
    assert memory.save(1,'lab',j.export(),r['head'])['appended']==0


def test_race(memory):
    j,i=journal(); r=memory.save(1,'lab',j.export()); original=j.export()
    def append(ch):
        k=LearningJournal(original); k.evidence(i,ch*64,'proof','supports')
        try: memory.save(1,'lab',k.export(),r['head']); return True
        except ValueError as e:
            assert 'Stale' in str(e); return False
    with ThreadPoolExecutor(max_workers=2) as pool: assert sorted(pool.map(append,['a','b']))==[False,True]
    assert memory.load(1,'lab')['event_count']==2


@pytest.mark.parametrize('uid,name',[(True,'lab'),(0,'lab'),(1,'../lab'),(1,'x'*81)])
def test_invalid_key(memory,uid,name):
    with pytest.raises(ValueError): memory.load(uid,name)


def test_bad_events(memory):
    with pytest.raises(ValueError): memory.save(1,'lab',[])
