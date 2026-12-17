import pytest
from logos_code_agents import start, advance

A, B, C, E = ('a'*64, 'b'*64, 'c'*64, 'e'*64)


def candidate():
    return advance(advance(start(A), 'ARCHITECT', A), 'CODER', B)


def make_tested(s=None):
    return advance(s or candidate(), 'TESTER', B, passed=True, evidence=E, trusted_test=True)


def test_success():
    s = advance(advance(make_tested(), 'OPTIMIZER', B), 'REVIEWER', B)
    assert s.stage == 'REVIEWED' and s.tested == B and s.evidence == E


def test_optimization_requires_retest():
    s = advance(make_tested(), 'OPTIMIZER', C)
    assert s.stage == 'TESTER' and s.tested is None and s.evidence is None
    with pytest.raises(ValueError): advance(s, 'REVIEWER', C)
    s = advance(s, 'TESTER', C, passed=True, evidence=E, trusted_test=True)
    assert advance(advance(s, 'OPTIMIZER', C), 'REVIEWER', C).stage == 'REVIEWED'


def test_retry_limit():
    s = candidate()
    for i in range(3):
        s = advance(s, 'TESTER', B, passed=False, evidence=E, trusted_test=True)
        if i < 2: s = advance(s, 'DEBUGGER', B)
    assert s.stage == 'FAILED' and s.retries == 3
    with pytest.raises(ValueError): advance(s, 'DEBUGGER', B)


@pytest.mark.parametrize('kwargs', [{}, {'passed':True, 'evidence':E}, {'passed':True,'trusted_test':True}, {'passed':1,'evidence':E,'trusted_test':True}])
def test_invalid_evidence(kwargs):
    with pytest.raises(ValueError): advance(candidate(), 'TESTER', B, **kwargs)


def test_wrong_candidate():
    with pytest.raises(ValueError): advance(candidate(), 'TESTER', C, passed=True, evidence=E, trusted_test=True)


def test_out_of_order():
    with pytest.raises(ValueError): advance(start(A), 'CODER', B)


def test_bad_digest():
    with pytest.raises(ValueError): start('oops')


def test_untrusted_role():
    with pytest.raises(ValueError): advance(start(A), 'ARCHITECT', B, trusted_test=True)


def test_immutable():
    s = start(A)
    t = advance(s, 'ARCHITECT', A)
    assert s.stage == 'ARCHITECT' and t.stage == 'CODER'


def test_wrong_review():
    s = advance(make_tested(), 'OPTIMIZER', B)
    with pytest.raises(ValueError): advance(s, 'REVIEWER', C)
