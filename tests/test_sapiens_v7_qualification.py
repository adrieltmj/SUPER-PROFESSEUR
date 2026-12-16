import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v7_qualification import choose,external_suite,authorization,EVALUATION_ENABLED
from super_professeur.sapiens_v7_exploration import POLICIES
from super_professeur.sapiens_v5_audit import evidence
A="a"*64;B="b"*64;C="c"*64
BASE={("development","case0")}
MORE=BASE|{("methods","case1")}
EXTRA=MORE|{("development","case2")}
def c(adapter,cases):return {"adapter_sha256":adapter,"correct_cases":cases}
def test_no_gain_and_strict_dominance():
    assert choose(A,BASE,dict(zip(POLICIES,[c(A,BASE),c(A,BASE)])))==(None,"no_retained_gain")
    assert choose(A,BASE,dict(zip(POLICIES,[c(B,MORE),c(C,EXTRA)])))[0]==POLICIES[1]
def test_tie_incomparable_or_same_adapter():
    assert choose(A,BASE,dict(zip(POLICIES,[c(B,MORE),c(C,MORE)])))[0] is None
    assert choose(A,BASE,dict(zip(POLICIES,[c(B,MORE),c(C,BASE|{("methods","other")})])))[0] is None
    assert choose(A,BASE,dict(zip(POLICIES,[c(B,MORE),c(B,MORE)])))[0]==POLICIES[0]
    with pytest.raises(ValueError):choose(A,BASE,dict(zip(POLICIES,[c(B,MORE),c(B,EXTRA)])))
def test_loss_and_false_gain_rejected():
    with pytest.raises(ValueError):choose(A,BASE,dict(zip(POLICIES,[c(B,set()),c(A,BASE)])))
    with pytest.raises(ValueError):choose(A,BASE,dict(zip(POLICIES,[c(A,MORE),c(A,BASE)])))
def test_known_holdout_cannot_be_external():
    rows=evidence()["final"]
    with pytest.raises(ValueError):external_suite(rows,digest(rows))
def test_evaluation_locked():
    assert EVALUATION_ENABLED is False
    with pytest.raises(PermissionError):authorization()
