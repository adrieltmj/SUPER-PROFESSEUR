import pytest
from super_professeur.sapiens import ReasoningError
from super_professeur.sapiens_proofs import consistency, proof


def negate(expr, count):
    for _ in range(count):
        expr = ['not', expr]
    return expr


def step(rule, refs, expression):
    return dict(rule=rule, refs=refs, expression=expression)


@pytest.mark.parametrize('last', [negate('P', 4), ['not', ['and', negate('P', 2), 'Q']]])
def test_consistency_at_node_boundary(last):
    premises = [negate('P', 10) for _ in range(11)] + [last]
    assert consistency(premises)['status'] == 'consistent'


def test_contradiction_at_node_boundary():
    premises = [negate('P', 10) for _ in range(11)] + [negate('P', 5)]
    result = proof(premises, 'P', [step('reiterate', [0], premises[0])])
    assert result['status'] == 'inconsistent_premises' and not result['verified']
    core = result['diagnosis']['contradiction_indices']
    assert len(core) == 2
    assert consistency([premises[i] for i in core])['status'] == 'inconsistent'
    for i in core:
        assert consistency([premises[j] for j in core if j != i])['status'] == 'consistent'


@pytest.mark.parametrize('premises,conclusion,rule,refs', [
    (['P'], 'P', 'reiterate', [0]),
    (['P', ['implies','P','Q']], 'Q', 'modus_ponens', [0,1]),
    (['P','Q'], ['and','P','Q'], 'and_intro', [0,1]),
    ([['and','P','Q']], 'Q', 'and_elim', [0]),
    ([['implies','P','Q'], ['not','Q']], ['not','P'], 'modus_tollens', [0,1]),
    ([['implies','P','Q'], ['implies','Q','R']], ['implies','P','R'], 'hypothetical_syllogism', [0,1]),
])
def test_six_rules(premises, conclusion, rule, refs):
    r = proof(premises, conclusion, [step(rule, refs, conclusion)])
    assert r['status'] == 'proved' and r['verified']


def test_affirming_consequent():
    r = proof([['implies','P','Q'],'Q'], 'P', [step('modus_ponens',[0,1],'P')])
    assert r['status'] == 'invalid_proof' and not r['verified']
    assert r['counterexample'] == {'P':False, 'Q':True}


def test_valid_incomplete_proof():
    r = proof(['P',['implies','P','Q']], 'Q', [step('reiterate',[0],'P')])
    assert r['status'] == 'valid_but_incomplete' and not r['verified']


def test_empty_consistency():
    assert consistency([])['status'] == 'consistent'


def test_forward_reference():
    with pytest.raises(ReasoningError):
        proof(['P'], 'P', [step('reiterate',[1],'P')])


def test_multistep_trace():
    r = proof(['P',['implies','P','Q'],['implies','Q','R']], 'R', [step('modus_ponens',[0,1],'Q'),step('modus_ponens',[3,2],'R')])
    assert r['status'] == 'proved'
    assert [s['refs'] for s in r['trace']] == [[0,1],[3,2]]
