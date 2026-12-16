import pytest
from super_professeur.sapiens_v7_historical_guard import screen, normalize, template


def rows(prompt='Compute 12 items', split='train'):
    return [{'id':'a','split':split,'prompt':prompt}]


def test_clean():
    r=screen(rows(),{'legacy':[{'prompt':'Different question'}]})
    assert r['exact_overlap_free'] and not r['training_authorized'] and not r['historical_coverage_verified']


@pytest.mark.parametrize('split',['train','feedback','transfer'])
def test_exact(split):
    r=screen(rows(split=split),{'legacy':[{'question':'  COMPUTE 12 ITEMS  '}]})
    assert not r['exact_overlap_free'] and r['exact_collisions'][0]['split']==split


def test_numeric_template():
    r=screen(rows(),{'legacy':[{'prompt':'Compute 99 items'}]})
    assert r['exact_overlap_free'] and r['manual_review_required'] and not r['semantic_independence_verified']


def test_unicode():
    assert normalize('L’atelier １２')=="l'atelier 12"
    assert template('Mass 12.5')==template('Mass 2,8')


@pytest.mark.parametrize('history',[{}, {'legacy':[]}, {'legacy':[{}]}])
def test_incomplete(history):
    with pytest.raises(ValueError): screen(rows(),history)


def test_duplicate():
    with pytest.raises(ValueError): screen(rows()+rows(),{'legacy':[{'prompt':'other'}]})


def test_invalid_split():
    with pytest.raises(ValueError): screen(rows(split='unknown'),{'legacy':[{'prompt':'other'}]})


def test_source_tracking():
    r=screen(rows(),{'b':[{'prompt':'Compute 12 items'}],'a':[{'question':'Compute 12 items'}]})
    assert r['exact_collisions'][0]['sources']==['a','b']
