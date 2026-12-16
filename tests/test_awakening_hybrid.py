import pytest
from super_professeur.hybrid import parse_question
from super_professeur.sapiens import execute_plan, ReasoningError


@pytest.mark.parametrize('question', [
    'add 3 from the previous result',
    'subtract 3 to the previous result',
    'ajoute 3 du résultat précédent',
    'soustrais 3 au résultat précédent',
    'multiply by 3 from the previous result',
    'divise par 3 au résultat précédent',
])
def test_ambiguous_followup(question):
    with pytest.raises(ReasoningError, match='Ambiguous'):
        parse_question(question, '12')


@pytest.mark.parametrize('question,expected', [
    ('add 3 to the previous result', '15'),
    ('subtract 3 from the previous result', '9'),
    ('ajoute 3 au résultat précédent', '15'),
    ('soustrais 3 du résultat précédent', '9'),
    ('puis multiplie le résultat par 3', '36'),
    ('then divide the result by 3', '4'),
])
def test_valid_followup(question, expected):
    p = parse_question(question, '12')
    r = execute_plan(p.steps, None)
    assert r['status'] == 'completed'
    assert r['steps'][-1]['output']['result'] == expected
    assert r['steps'][-1]['verification']['status'] == 'verified'


@pytest.mark.parametrize('question', [
    'distance à -3 m/s pendant 4 s',
    'travel at -3 m/s for 4 seconds',
    'distance at 3 m/s for -4 seconds',
])
def test_invalid_distance(question):
    with pytest.raises(ReasoningError, match='nonnegative'):
        parse_question(question)


@pytest.mark.parametrize('question,field,expected', [
    ('distance à 3 m/s pendant 4 s', 'displacement_m', '12'),
    ('travel at 0 m/s for 4 seconds', 'displacement_m', '0'),
    ('kinetic energy of 2 kg at -3 m/s', 'energy_J', '9'),
])
def test_valid_physics(question, field, expected):
    r = execute_plan(parse_question(question).steps, None)
    assert r['status'] == 'completed'
    assert r['steps'][-1]['output']['results'][field] == expected
    assert r['steps'][-1]['verification']['status'] == 'verified'
