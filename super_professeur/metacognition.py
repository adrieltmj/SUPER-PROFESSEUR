"""Functional self-model and bounded mathematical research, not consciousness."""
from fractions import Fraction
from math import comb
import re

MISSION = 'Develop human knowledge and autonomy through reproducible teaching.'


def self_model(diagnostic=None):
    """Report observed limits, never infer unmeasured abilities or sentience."""
    state = {'identity': 'SUPER PROFESSEUR', 'role': 'AI educator and research assistant',
             'mission': MISSION, 'subjective_consciousness': 'not_established',
             'evidence_status': 'missing', 'reasoning_feedback': None,
             'next_priority': 'obtain_verified_diagnostic', 'training_authorized': False,
             'network_authorized': False, 'self_modification_authorized': False}
    if diagnostic is None:
        return state
    if diagnostic.get('complete') is not True or diagnostic.get('weights_unchanged') is not True:
        raise ValueError('Incomplete diagnostic or changed weights')
    if diagnostic.get('training_performed') is not False or diagnostic.get('optimizer_steps') != 0:
        raise ValueError('Expected inference-only baseline')
    run = diagnostic.get('run_id')
    if not isinstance(run, str) or not re.fullmatch(r'[0-9]{1,24}', run):
        raise ValueError('Invalid run identity')
    score = diagnostic['feedback_scores']['overall']
    correct, total = score['correct'], score['total']
    if type(correct) is not int or type(total) is not int or not 0 <= correct <= total <= 100000 or total == 0:
        raise ValueError('Invalid score')
    state.update(evidence_status='supplied_report_not_authenticated',
                 reasoning_feedback={'correct': correct, 'total': total, 'run_id': run},
                 next_priority='diagnose_and_prepare_corrections' if 5*correct < 4*total else 'seek_independent_evaluation')
    return state


def research_plan(question, budget=20):
    """A proposal only; budget is a maximum count, not execution permission."""
    if not isinstance(question, str) or not 1 <= len(question.strip()) <= 2000:
        raise ValueError('Invalid research question')
    if type(budget) is not int or not 1 <= budget <= 100:
        raise ValueError('Invalid research budget')
    return {'question': question.strip(), 'max_checks': budget,
            'stages': ['literature_review', 'define_assumptions', 'generate_hypotheses',
                       'seek_counterexamples', 'formal_proof_or_experiment',
                       'independent_review', 'reproducible_teaching'],
            'status': 'proposal', 'novelty_verified': False, 'teaching_as_fact': False,
            'execution_authorized': False}


def _coefficients(values):
    if not isinstance(values, (list, tuple)) or not 1 <= len(values) <= 9:
        raise ValueError('Expected polynomial of degree at most 8')
    out = []
    for v in values:
        if not isinstance(v, str) or not re.fullmatch(r'-?[0-9]{1,20}(?:/[1-9][0-9]{0,19})?', v):
            raise ValueError('Expected bounded rational coefficient')
        out.append(Fraction(v))
    return out


def sum_polynomial(values):
    """Construct S(n)=sum_{k=0}^{n-1} p(k) using exact coefficient matching.

    Proof: S(0)=0 and S(n+1)-S(n)=p(n) as a polynomial identity;
    induction proves the sum for nonnegative integers. Coefficients ascending.
    """
    p = _coefficients(values)
    residual = p.copy()
    s = [Fraction(0)] * (len(p)+1)
    for j in range(len(p), 0, -1):
        s[j] = residual[j-1] / j
        for i in range(j):
            residual[i] -= s[j] * comb(j, i)
    check = [sum(s[j]*comb(j,i) for j in range(i+1,len(s))) for i in range(len(p))]
    if any(residual) or check != p or s[0] != 0:
        raise ArithmeticError('Polynomial identity verification failed')
    return {'input_coefficients': [str(x) for x in p],
            'sum_coefficients': [str(x) for x in s],
            'domain': 'nonnegative integers', 'proof': 'zero initial value and exact forward-difference identity; induction',
            'identity_verified': True, 'novelty_verified': False,
            'independent_review': False, 'training_performed': False}
