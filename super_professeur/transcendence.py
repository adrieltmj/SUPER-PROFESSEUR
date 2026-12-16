"""Reproducible bilingual lessons from bounded, doubly checked polynomial claims."""
from copy import deepcopy
from fractions import Fraction
from math import lcm
import re
from .theorema import verify_identity
from .veritas_supreme import audit_identity, decode, digest


def _value(terms, point):
    result = Fraction(0)
    for powers, coefficient in terms:
        for x, p in zip(point, powers):
            coefficient *= x**p
        result += coefficient
    return str(result)


def build_lesson(left, right, variables, language='fr'):
    if language not in ('fr', 'en') or type(variables) is not int or not 1 <= variables <= 3:
        raise ValueError('Invalid language or variable count')
    a, b = decode(left, variables), decode(right, variables)
    if lcm(*(c.denominator for _, c in a+b)).bit_length() > 4096:
        raise ValueError('Combined denominator exceeds resource bound')
    proof = verify_identity(left, right, variables)
    claim = {k: proof[k] for k in ('status', 'counterexample')}
    audit = audit_identity(left, right, variables, claim)
    if not audit['claim_verified'] or audit['actual_status'] != claim['status']:
        raise ArithmeticError('Verification disagreement')
    fr = language == 'fr'
    proved = claim['status'] == 'proved'
    steps = [
        'Regrouper les monômes de mêmes exposants et soustraire les deux polynômes.' if fr else 'Combine like monomials and subtract the two polynomials.',
        ('Tous les coefficients du résidu sont nuls.' if fr else 'All residual coefficients are zero.') if proved else ('Le résidu contient un coefficient non nul.' if fr else 'The residual has a nonzero coefficient.'),
        ('Contrôler exactement chaque point de la grille : la borne sur les racines garantit l’identité.' if fr else 'Check every grid point exactly: the polynomial root bound establishes the identity.') if proved else ('Substituer le contre-exemple et constater deux valeurs différentes.' if fr else 'Substitute the counterexample and observe two different values.')
    ]
    point = [-2]*variables
    exercise = dict(point=point, question='Calculer les deux membres en ce point, sans consulter le corrigé.' if fr else 'Evaluate both sides at this point without consulting the answer key.',
                    hints=['Calculer les puissances puis additionner les monômes.' if fr else 'Evaluate powers, then add the monomials.'])
    answer = dict(left=_value(a,point),right=_value(b,point))
    report = dict(protocol='transcendence-polynomial-v1', language=language,
                  inputs=deepcopy(dict(left=left,right=right,variables=variables)),
                  status=claim['status'], steps=steps, residual=proof['residual'], counterexample=claim['counterexample'],
                  verification=audit, exercise=exercise, answer_key=answer,
                  scope='polynomial identities over rational and real tuples, total degree <= 8',
                  external_review=False, novelty_verified=False, automatic_publication=False, training_authorized=False)
    return dict(report,lesson_sha256=digest(report))


def reproduce(lesson):
    if not isinstance(lesson,dict) or lesson.get('protocol') != 'transcendence-polynomial-v1':
        raise ValueError('Invalid lesson')
    rebuilt = build_lesson(**lesson['inputs'],language=lesson['language'])
    return rebuilt == lesson


def grade(lesson, left, right):
    if not reproduce(lesson):
        raise ValueError('Lesson integrity mismatch')
    def parse(value):
        if not isinstance(value,str) or not re.fullmatch(r'-?[0-9]{1,1400}(?:/[1-9][0-9]{0,1399})?',value):
            raise ValueError('Expected bounded exact rational')
        return Fraction(value)
    expected = lesson['answer_key']
    return dict(left_correct=parse(left)==Fraction(expected['left']),right_correct=parse(right)==Fraction(expected['right']))
