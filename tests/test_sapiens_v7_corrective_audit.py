import pytest
from super_professeur.sapiens_v7_corrective_audit import MODULES,build_plan,validate_partition,authorization
from super_professeur.sapiens_v7_corrective_qualification import digest


def rows(): return [r for m in MODULES for r in m.corpus()]


def test_plan():
    p=build_plan(); m=p['manifest']
    assert m['sizes']=={'train':688,'feedback':208,'transfer':64}
    assert p['manifest_sha256']==digest(m)
    assert len(m['stages'])==6 and len(p['training_examples'])==688
    assert not m['training_enabled'] and not m['trainer_integrated']


def test_deterministic(): assert build_plan()==build_plan()


def test_no_holdout_exposure():
    p=build_plan(); ids={r['id'] for r in p['training_examples']}
    assert all(r['split']=='train' for r in p['training_examples'])
    assert not ids & {r['id'] for r in rows() if r['split']!='train'}


@pytest.mark.parametrize('field',['id','prompt','group','language','chosen','split'])
def test_tamper(field):
    r=rows()
    if field=='group':
        r[0]['group']=next(x['group'] for x in r if x['split']!=r[0]['split'])
    elif field=='language': r[0]['language']='other'
    elif field=='split': r[0]['split']='other'
    elif field=='chosen': r[0]['chosen']='invalid'
    else: r[0][field]=r[1][field]
    if field!='id': r[0]['id']=digest({k:v for k,v in r[0].items() if k!='id'}) if field!='chosen' else r[0]['id']
    with pytest.raises(ValueError): validate_partition(r)


def test_locked():
    with pytest.raises(PermissionError): authorization()
