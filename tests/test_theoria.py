import pytest
from super_professeur.theoria import discover

M=[0,1,0]; A=[1,0,-2]; F=[1,1,-2]; Z=[0,0,0]
TRAIN=[{'x':['2','3'],'y':'6'},{'x':['3','5'],'y':'15'},{'x':['4','7'],'y':'28'}]
HELD=[{'x':['5','9'],'y':'45','tolerance':'0'},{'x':['6','11'],'y':'66','tolerance':'0'}]


def test_force():
    r=discover([M,A],F,TRAIN,HELD)
    assert r['training_candidates']==[{'powers':[1,1],'scale':'1'}]
    assert r['status']=='consistent_with_reserved' and not r['physical_law_verified']


def test_contradiction():
    h=[dict(HELD[0],y='46'),HELD[1]]
    good=discover([M,A],F,TRAIN,HELD); bad=discover([M,A],F,TRAIN,h)
    assert bad['status']=='contradicted_by_reserved' and bad['candidate_sha256']==good['candidate_sha256']


def test_tolerance():
    h=[dict(HELD[0],y='46',tolerance='1'),HELD[1]]
    assert discover([M,A],F,TRAIN,h)['status']=='consistent_with_reserved'


def test_dimension_failure():
    assert discover([M,A],[0,0,8],TRAIN,HELD)['dimensionally_compatible']==0


def test_no_fit():
    assert discover([M,A],F,[dict(TRAIN[0],y='7'),*TRAIN[1:]],HELD)['status']=='no_candidate'


def test_ambiguity():
    t=[{'x':[str(n),str(n)],'y':str(n*n)} for n in (2,3,4)]
    h=[{'x':[str(n),str(n+1)],'y':str(n*(n+1)),'tolerance':'0'} for n in (5,6)]
    r=discover([Z,Z],Z,t,h)
    assert r['status']=='ambiguous_training' and len(r['training_candidates'])>1 and not r['checks']


def test_energy_scale():
    t=[{'x':[str(m),str(v)],'y':str(m*v*v//2)} for m,v in ((2,3),(4,5),(6,7))]
    h=[{'x':['8','9'],'y':'324','tolerance':'0'},{'x':['10','11'],'y':'605','tolerance':'0'}]
    assert discover([M,[1,0,-1]],[2,1,-2],t,h)['training_candidates']==[{'powers':[1,2],'scale':'1/2'}]


@pytest.mark.parametrize('t,h',[(TRAIN[:2],HELD),(TRAIN,HELD[:1]),(TRAIN+[TRAIN[0]],HELD),(TRAIN,[dict(HELD[0],x=TRAIN[0]['x']),HELD[1]]),(TRAIN,[dict(HELD[0],tolerance='-1'),HELD[1]]),([dict(TRAIN[0],x=['0','3']),*TRAIN[1:]],HELD),([dict(TRAIN[0],y='NaN'),*TRAIN[1:]],HELD)])
def test_invalid(t,h):
    with pytest.raises(ValueError): discover([M,A],F,t,h)


@pytest.mark.parametrize('dims', [[],[[1,2]],[[True,0,0]],[[9,0,0]]])
def test_invalid_dimension(dims):
    with pytest.raises(ValueError): discover(dims,F,TRAIN,HELD)
