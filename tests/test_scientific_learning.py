import pytest
from super_professeur.scientific_learning import LearningJournal


def setup():
    j=LearningJournal(); i=j.propose('A polynomial identity','math','agent')
    return j,i


def support(j,i):
    j.evidence(i,'a'*64,'exact arithmetic','supports')


def accept(j,i):
    j.review(i,'reviewer',j.state(i)['evidence_head'],'accept')


def test_proposal():
    j,i=setup(); assert j.state(i)['status']=='hypothesis' and not j.state(i)['teaching_as_fact']


def test_review():
    j,i=setup(); support(j,i); accept(j,i)
    assert j.state(i)['status']=='review_recorded' and not j.state(i)['independent_review_authenticated']
    assert not j.state(i)['training_authorized'] and not j.state(i)['teaching_as_fact']


def test_counterexample():
    j,i=setup(); support(j,i); accept(j,i); j.evidence(i,'b'*64,'counterexample','refutes')
    assert j.state(i)['status']=='contested'
    with pytest.raises(ValueError): accept(j,i)


def test_stale_review():
    j,i=setup(); support(j,i); head=j.state(i)['evidence_head']; j.evidence(i,'b'*64,'repeat','supports')
    with pytest.raises(ValueError): j.review(i,'reviewer',head,'accept')


def test_self_review():
    j,i=setup(); support(j,i)
    with pytest.raises(ValueError): j.review(i,'AGENT',j.state(i)['evidence_head'],'accept')


def test_no_evidence():
    j,i=setup()
    with pytest.raises(ValueError): accept(j,i)


def test_inconclusive():
    j,i=setup(); j.evidence(i,'a'*64,'test','inconclusive')
    with pytest.raises(ValueError): accept(j,i)


def test_duplicate():
    j,i=setup(); support(j,i)
    with pytest.raises(ValueError): support(j,i)


def test_withdrawal():
    j,i=setup(); j.withdraw(i,'incorrect premise')
    assert j.state(i)['status']=='withdrawn'
    with pytest.raises(ValueError): support(j,i)


def test_replay():
    j,i=setup(); support(j,i); accept(j,i)
    assert LearningJournal(j.export()).state(i)==j.state(i)


def test_tamper():
    j,i=setup(); support(j,i); events=j.export(); events[1]['payload']['method']='changed'
    with pytest.raises(ValueError): LearningJournal(events)


def test_copy():
    j,i=setup(); e=j.export(); e[0]['payload']['claim']='changed'; assert j.state(i)['claim']=='A polynomial identity'


@pytest.mark.parametrize('artifact,outcome',[('bad','supports'),('a'*64,'certain')])
def test_invalid(artifact,outcome):
    j,i=setup()
    with pytest.raises(ValueError): j.evidence(i,artifact,'method',outcome)
