import pytest
from super_professeur.curiosity import prioritize


def topic(q='Prove a sum identity', **changes):
    return dict(dict(question=q,domain='math',correct=1,total=5,educational_value=4,
                     testability=5,checks=3,requires_external=False,risk='low'), **changes)


def test_priority():
    r=prioritize([topic('mastered',correct=5),topic('weak',correct=0)])
    assert r['selected'][0]['question']=='weak'


def test_unknown():
    e=prioritize([topic(correct=None,total=None)])['selected'][0]
    assert e['observed_gap'] is None and e['next_action']=='assess_skill'


@pytest.mark.parametrize('changes,reason', [({'requires_external':True},'external_access_required'),({'risk':'review_required'},'review_required'),({'testability':0},'not_testable')])
def test_deferred(changes,reason):
    r=prioritize([topic(**changes)])
    assert not r['selected'] and r['deferred'][0]['reason']==reason


def test_budget():
    r=prioritize([topic('A',checks=4),topic('B',checks=4)],max_checks=5)
    assert r['planned_checks']==4 and r['remaining_checks']==1 and len(r['deferred'])==1


def test_limit():
    r=prioritize([topic('A'),topic('B')],limit=1)
    assert len(r['selected'])==1


def test_order():
    a,b=topic('A'),topic('B')
    assert prioritize([a,b])['selected']==prioritize([b,a])['selected']


def test_duplicate():
    with pytest.raises(ValueError): prioritize([topic('A b'),topic('a  B')])


@pytest.mark.parametrize('changes',[{'correct':6},{'total':0},{'correct':None},{'checks':True},{'educational_value':6},{'requires_external':1}])
def test_invalid(changes):
    with pytest.raises(ValueError): prioritize([topic(**changes)])


def test_locked():
    r=prioritize([topic()]); assert not r['automatic_execution'] and not r['training_authorized'] and not r['network_authorized'] and not r['selected'][0]['execution_authorized']
