import pytest
from super_professeur.identitas_integration import polynomial_cycle, plan_research
from super_professeur.scientific_learning import LearningJournal
from super_professeur.veritas_supreme import digest

TRAIN=['0','1','4','9']; HELD=['16','25']; REF=[dict(powers=[2],coefficient='1')]

@pytest.mark.parametrize('lang',['fr','en'])
def test_cycle(lang):
    r=polynomial_cycle(TRAIN,HELD,REF,lang)
    assert r['lesson']['status']=='proved' and r['lesson']['language']==lang
    assert r['lesson']['verification']['claim_verified']
    assert r['sample_claim']['status']==r['identity_claim']['status']=='awaiting_review'
    assert len(r['journal'])==4 and LearningJournal(r['journal']).export()==r['journal']
    assert not r['sequence_law_proved'] and not r['reference_authenticated']


def test_counterexample_stops():
    r=polynomial_cycle(TRAIN,['17','25'],REF)
    assert r['lesson'] is None and r['identity_claim'] is None
    assert r['sample_claim']['status']=='contested'


def test_wrong_reference():
    r=polynomial_cycle(TRAIN,HELD,[dict(powers=[1],coefficient='1')])
    assert r['lesson']['status']=='refuted' and r['identity_claim']['status']=='contested'
    assert r['sample_claim']['status']=='awaiting_review'


def test_no_candidate():
    r=polynomial_cycle(['1','2','4','8'],['16','32'],REF)
    assert r['discovery']['status']=='no_candidate' and r['lesson'] is None


def test_rational_conversion():
    r=polynomial_cycle(['1/2','1','3/2','2'],['5/2','3'],[dict(powers=[0],coefficient='1/2'),dict(powers=[1],coefficient='1/2')])
    assert r['lesson']['status']=='proved'


def test_hash_and_determinism():
    r=polynomial_cycle(TRAIN,HELD,REF)
    assert r==polynomial_cycle(TRAIN,HELD,REF)
    assert r['report_sha256']==digest({k:v for k,v in r.items() if k!='report_sha256'})


def test_locked():
    r=polynomial_cycle(TRAIN,HELD,REF)
    assert not any(r[k] for k in ('training_authorized','network_authorized','automatic_publication','novelty_verified','external_review'))


def test_plan():
    t=dict(question='Study polynomial identities',domain='math',correct=None,total=None,educational_value=5,testability=5,checks=2,requires_external=False,risk='low')
    r=plan_research([t]); assert r['priorities']['selected'][0]['next_action']=='assess_skill'
    assert not r['automatic_execution'] and not r['training_authorized']


def test_invalid_reference():
    with pytest.raises(ValueError): polynomial_cycle(TRAIN,HELD,[dict(powers=[9],coefficient='1')])


def test_invalid_language():
    with pytest.raises(ValueError): polynomial_cycle(TRAIN,HELD,REF,'es')
