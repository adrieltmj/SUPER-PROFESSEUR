import pytest
from super_professeur.metacognition import self_model, research_plan, sum_polynomial


def diagnostic():
    return dict(complete=True, weights_unchanged=True, training_performed=False,
                optimizer_steps=0, run_id='49770448514',
                feedback_scores={'overall': {'correct': 0, 'total': 56}})


def test_identity():
    r = self_model()
    assert r['subjective_consciousness'] == 'not_established'
    assert r['reasoning_feedback'] is None and not r['training_authorized']


def test_diagnostic():
    r = self_model(diagnostic())
    assert r['reasoning_feedback']['total'] == 56
    assert r['next_priority'] == 'diagnose_and_prepare_corrections'
    assert r['evidence_status'] == 'supplied_report_not_authenticated'


@pytest.mark.parametrize('field,value',[('complete',False),('weights_unchanged',False),('training_performed',True),('optimizer_steps',1),('run_id','wrong')])
def test_invalid_evidence(field,value):
    d=diagnostic(); d[field]=value
    with pytest.raises(ValueError): self_model(d)


def test_research_locked():
    r=research_plan('Find a polynomial sum identity')
    assert not r['execution_authorized'] and not r['teaching_as_fact']


@pytest.mark.parametrize('p,s',[(['1'],['0','1']),(['0','1'],['0','-1/2','1/2']),(['0','0','1'],['0','1/6','-1/2','1/3']),(['1/2'],['0','1/2'])])
def test_sum(p,s):
    r=sum_polynomial(p)
    assert r['sum_coefficients']==s and r['identity_verified'] and not r['novelty_verified']


@pytest.mark.parametrize('p',[[],['1/0'],['x'],['1']*10])
def test_invalid_poly(p):
    with pytest.raises(ValueError): sum_polynomial(p)
