from concurrent.futures import ThreadPoolExecutor
import pytest
from super_professeur.storage import Store
from super_professeur.sapiens_context import Context, ContextError
from super_professeur.sapiens_context_results import ContextResults, ContextConflict


@pytest.fixture
def state(tmp_path):
    store=Store(str(tmp_path/'context.db')); store.initialize()
    with store.connect() as db:
        db.executemany('INSERT INTO users VALUES(?,?,?,?)',[(1,'first','dummy',0),(2,'second','dummy',0)])
    ctx=Context(store); ctx.initialize()
    results=ContextResults(store); results.initialize()
    ident=ctx.create(1,'Algebra','math')['id']
    return store,ctx,results,ident


@pytest.mark.parametrize('topic,domain',[('Physics','math'),('Algebra','physics'),('Algebra',None)])
def test_change_invalidates(state,topic,domain):
    _,ctx,r,i=state
    assert r.write(1,i,'42',0)==1
    ctx.update(1,i,topic,domain)
    assert r.read(1,i)==(None,2)
    with pytest.raises(ContextConflict): r.write(1,i,'43',1)
    assert r.write(1,i,'12',2)==3


def test_empty_context_revision(state):
    _,ctx,r,i=state
    assert r.read(1,i)==(None,0)
    ctx.update(1,i,'Physics')
    assert r.read(1,i)==(None,1)
    with pytest.raises(ContextConflict): r.write(1,i,'3',0)


def test_unchanged_context(state):
    _,ctx,r,i=state
    r.write(1,i,'5',0)
    ctx.update(1,i,'Algebra','math')
    assert r.read(1,i)==('5',1)


@pytest.mark.parametrize('revision',[False,0.0,-1,'0'])
def test_invalid_revision(state,revision):
    _,_,r,i=state
    with pytest.raises(ValueError): r.write(1,i,'5',revision)
    assert r.read(1,i)==(None,0)


def test_owner_and_delete(state):
    store,ctx,r,i=state
    r.write(1,i,'5',0)
    for action in (lambda: r.read(2,i),lambda: r.write(2,i,'7',1),lambda: ctx.update(2,i,'Physics'),lambda: ctx.delete(2,i)):
        with pytest.raises(LookupError): action()
    assert r.read(1,i)==('5',1)
    ctx.delete(1,i)
    with pytest.raises(LookupError): r.read(1,i)
    with store.connect() as db: assert db.execute('SELECT count(*) FROM sapiens_result').fetchone()[0]==0


def test_concurrent_writes(state):
    _,_,r,i=state
    def write(value):
        try: r.write(1,i,str(value),0); return True
        except ContextConflict: return False
    with ThreadPoolExecutor(max_workers=4) as pool: assert sum(pool.map(write,range(4)))==1
    assert r.read(1,i)[1]==1


def test_existing_context_without_result_initializer(tmp_path):
    store=Store(str(tmp_path/'legacy.db')); store.initialize()
    with store.connect() as db: db.execute('INSERT INTO users VALUES(?,?,?,?)',(1,'first','dummy',0))
    ctx=Context(store); ctx.initialize(); i=ctx.create(1,'Algebra')['id']
    ctx.update(1,i,'Physics')
    assert ContextResults(store).read(1,i)==(None,1)
