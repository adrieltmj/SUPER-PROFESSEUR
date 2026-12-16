import pytest
from super_professeur.metacognition_evolution import assess, digest


def receipt(protocol, **fields):
    body = dict(protocol=protocol, training_authorized=False, network_authorized=False, novelty_verified=False, **fields)
    return dict(body, report_sha256=digest(body, protocol != 'prometheus-local-review-v1'))


def math_report(status, lesson=None):
    return receipt('identitas-polynomial-cycle-v1', discovery={'status':status}, lesson=lesson,
                   sequence_law_proved=False, reference_authenticated=False)


@pytest.mark.parametrize('status,lesson,action', [
    ('counterexample_found',None,'inspect_counterexample'),
    ('no_candidate',None,'reconsider_model_family'),
    ('consistent_with_reserved_samples',{'status':'refuted'},'inspect_reference_disagreement'),
    ('consistent_with_reserved_samples',{'status':'proved'},'seek_independent_sequence_evidence')])
def test_math(status,lesson,action):
    assert assess(math_report(status,lesson))['actions'][0]['code']==action


@pytest.mark.parametrize('status,adequate,action', [
    ('inconclusive_numeric_resolution',False,'review_resolution'),
    ('model_not_supported',True,'inspect_model_mismatch'),
    ('consistent_synthetic_model',True,'seek_empirical_evidence')])
def test_physics(status,adequate,action):
    r=receipt('identitas-oscillator-cycle-v1', status=status, numerical_resolution_adequate=adequate,
              simulation_only=True, empirical_validation=False)
    assert assess(r)['actions'][0]['code']==action


@pytest.mark.parametrize('status,refs,action',[('no_matching_local_metadata',[],'expand_bibliography_proposal'),('metadata_review_pending',[{'title':'Énergie'}],'review_full_text_and_retractions')])
def test_bibliography(status,refs,action):
    r=receipt('prometheus-local-review-v1',status=status,references=refs)
    assert assess(r)['actions'][0]['code']==action


def test_tamper():
    r=math_report('no_candidate'); r['discovery']['status']='counterexample_found'
    with pytest.raises(ValueError,match='checksum'): assess(r)


def test_permission():
    r=math_report('no_candidate'); r['training_authorized']=True
    r['report_sha256']=digest({k:v for k,v in r.items() if k!='report_sha256'})
    with pytest.raises(ValueError,match='permission'): assess(r)


def test_inconsistent():
    with pytest.raises(ValueError,match='Inconsistent'): assess(math_report('no_candidate',{'status':'proved'}))


def test_unknown():
    with pytest.raises(ValueError,match='Unsupported'): assess(receipt('other'))


def test_locked():
    r=assess(math_report('no_candidate'))
    assert r['receipt_checksum_verified']
    assert not any(r[k] for k in ('source_authenticated','measured_neural_deficit','correction_executed','automatic_execution','training_authorized','network_authorized','self_modification_authorized'))
    assert r['report_sha256']==digest({k:v for k,v in r.items() if k!='report_sha256'})
