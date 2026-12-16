import pytest
from urllib.parse import quote
from super_professeur.prometheus_explorer import review_queue,digest


def record(doi='10.1234/a',title='Oscillateur harmonique',**changes):
    r=dict(doi=doi,title=title,year=2020,kind='journal-article',source='https://doi.org/'+quote(doi,safe='/'),provider='crossref',status='metadata_only',scientific_claim_verified=False)
    r.update(changes)
    return dict(r,sha256=digest(r))


class Local:
    def __init__(self,rows): self.rows=rows
    def search(self,q,limit):
        assert limit==20
        return self.rows


def test_rank():
    r=review_queue(Local([record('10.1234/b','Harmonique'),record(),record('10.1234/c','Optique')]),'oscillateur harmonique')
    assert [v['metadata']['doi'] for v in r['references']]==['10.1234/a','10.1234/b']
    assert r['status']=='metadata_review_pending'


def test_accent():
    assert review_queue(Local([record(title='Énergie')]),'energie')['references']


def test_empty():
    assert review_queue(Local([]),'physics')['status']=='no_matching_local_metadata'


def test_locked():
    r=review_queue(Local([record()]),'harmonique')
    assert not any(r[k] for k in ('training_authorized','network_authorized','automatic_teaching','novelty_verified','literature_coverage_complete'))
    ref=r['references'][0]
    assert not ref['full_text_read'] and not ref['scientific_claim_verified'] and ref['retraction_status']=='unknown'


def test_digest():
    r=review_queue(Local([record()]),'harmonique')
    assert r['report_sha256']==digest({k:v for k,v in r.items() if k!='report_sha256'})


def test_tamper():
    r=record(); r['title']='Changed'
    with pytest.raises(ValueError): review_queue(Local([r]),'changed')


@pytest.mark.parametrize('change',[{'source':'https://example.org'},{'scientific_claim_verified':True},{'year':True},{'status':'verified'},{'provider':'other'},{'title':''}])
def test_metadata(change):
    with pytest.raises(ValueError): review_queue(Local([record(**change)]),'harmonique')


def test_duplicate():
    with pytest.raises(ValueError): review_queue(Local([record(),record()]),'harmonique')


@pytest.mark.parametrize('q,n',[('',5),('x'*301,5),('de la',5),('science',True),('science',21)])
def test_bounds(q,n):
    with pytest.raises(ValueError): review_queue(Local([]),q,n)


def test_limit():
    r=review_queue(Local([record('10.1234/b'),record()]),'harmonique',1)
    assert len(r['references'])==1 and r['references'][0]['metadata']['doi']=='10.1234/a'
