import pytest
from super_professeur.crossref import acquire
from super_professeur.science import Science, Publication
from super_professeur.storage import Store
from super_professeur.knowledge import Knowledge
from super_professeur.prometheus_explorer import review_queue
from super_professeur.metacognition_evolution import assess


@pytest.fixture
def library(tmp_path):
    store = Store(str(tmp_path/'science.db'))
    store.initialize()
    science = Science(store)
    science.initialize()
    return science


def acquire_one(**changes):
    item = {'DOI':'10.1234/a','title':['Énergie oscillateur'],'published':{'date-parts':[[2020]]},'type':'journal-article'}
    item.update(changes)
    return acquire('energie', transport=lambda _: {'message':{'items':[item]}})


@pytest.mark.parametrize('changes', [dict(title='Énergie'),dict(type=['journal-article']),dict(type={}),dict(published={'date-parts':[{}]}),dict(published={'date-parts':{}})])
def test_reject_malformed_crossref(changes):
    assert acquire_one(**changes)==[]


@pytest.mark.parametrize('field,value', [('title',123),('kind',[]),('doi',123)])
def test_publication_strict_types(field,value):
    data=dict(doi='10.1234/a',title='Physics',kind='journal-article')
    data[field]=value
    with pytest.raises(ValueError): Publication(**data)


def test_real_bibliography(library):
    records=acquire_one()
    assert library.ingest(records)==1
    report=review_queue(library,'energie')
    assert report['references'][0]['metadata']['title']=='Énergie oscillateur'
    assert assess(report)['actions'][0]['code']=='review_full_text_and_retractions'
    assert not report['references'][0]['scientific_claim_verified']
    knowledge=Knowledge(library.store); knowledge.initialize()
    assert not knowledge.search('oscillateur')


def test_real_empty_bibliography(library):
    assert assess(review_queue(library,'oscillateur'))['actions'][0]['code']=='expand_bibliography_proposal'


def test_corrupt_bibliography(library):
    library.ingest(acquire_one())
    with library.store.connect() as db:
        db.execute("UPDATE publications SET sha256='bad'")
    with pytest.raises(RuntimeError,match='integrity'): review_queue(library,'energie')
