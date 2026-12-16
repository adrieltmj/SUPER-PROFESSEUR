import pytest
from super_professeur.sapiens_causal import CausalModel, CausalError, compare, compare_hypotheses


def model():
    return CausalModel({'U':'1/2'},{'X':'U','Y':'X'})


def test_input_mutation():
    equations={'X':'U','Y':['not','X']}
    m=CausalModel({'U':'1/2'},equations)
    equations['Y'][1]='missing'
    equations['X']=True
    assert m.query('Y')['probability']=='1/2'


@pytest.mark.parametrize('outcome',[[],{},None,True])
def test_invalid_outcome(outcome):
    with pytest.raises(CausalError): model().query(outcome)


@pytest.mark.parametrize('treatment',[[],{},None,True])
def test_invalid_treatment(treatment):
    with pytest.raises(CausalError): compare({'U':'1/2'},{'X':'U','Y':'X'},'Y',treatment)


def test_invalid_hypothesis_outcome():
    h=[dict(name=n,noise={'U':'1/2'},equations={'X':'U','Y':'X'}) for n in ('a','b')]
    with pytest.raises(CausalError): compare_hypotheses(h,[],'X')


def test_confounding():
    r=compare({'U':'1/2'},{'X':'U','Y':'U'},'Y','X')
    assert r['observational_difference']=='1' and r['average_causal_effect']=='0'
    assert not r['empirical_causality_verified']


def test_causal_effect():
    assert compare({'U':'1/2'},{'X':'U','Y':'X'},'Y','X')['average_causal_effect']=='1'


def test_distinguishing_hypotheses():
    h=[dict(name=n,noise={'U':'1/2'},equations={'X':'U','Y':y}) for n,y in [('causal','X'),('confounded','U')]]
    r=compare_hypotheses(h,'Y','X')
    assert r['comparisons'][0]['same_observed_pair_distribution']
    assert r['comparisons'][0]['distinguishing_interventions']==[{'X':False},{'X':True}]
    assert r['selected_hypothesis'] is None and not r['empirical_causality_verified']


def test_counterfactual():
    r=model().query('Y',observe={'X':True},intervene={'X':False},mode='counterfactual')
    assert r['probability']=='0' and r['evidence_probability']=='1/2'


def test_impossible_evidence():
    r=model().query('Y',observe={'X':True},intervene={'X':False})
    assert r['status']=='impossible_evidence' and r['probability'] is None
