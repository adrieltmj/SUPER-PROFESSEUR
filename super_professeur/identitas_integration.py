"""Explicit offline research cycle; no autonomous execution or neural updates."""
from fractions import Fraction
from math import factorial
from .metacognition import self_model, research_plan
from .curiosity import prioritize
from .mathematical_discovery import discover
from .scientific_learning import LearningJournal
from .transcendence import build_lesson, reproduce
from .veritas_supreme import digest


def plan_research(topics, diagnostic=None, max_checks=20):
    return dict(identity=self_model(diagnostic), priorities=prioritize(topics,max_checks),
                automatic_execution=False, training_authorized=False)


def _power_terms(coefficients):
    # Convert Newton's binomial basis to the ordinary power basis.
    result=[Fraction(0)]*len(coefficients)
    basis=[Fraction(1)]
    for j,c in enumerate(coefficients):
        for i,b in enumerate(basis):
            result[i]+=Fraction(c)*b/factorial(j)
        nxt=[Fraction(0)]*(len(basis)+1)
        for i,b in enumerate(basis):
            nxt[i]-=j*b
            nxt[i+1]+=b
        basis=nxt
    return [dict(powers=[i],coefficient=str(c)) for i,c in enumerate(result) if c]


def polynomial_cycle(training, reserved, reference, language='fr'):
    """Explicitly requested bounded calculation. Reference is caller-supplied.

    Agreement with the reference proves only an identity between two explicit
    polynomials, never that the sampled sequence follows it at all indices.
    """
    if language not in ('fr','en'):
        raise ValueError('Invalid language')
    discovery=discover(training,reserved)
    journal=LearningJournal()
    sample_claim=journal.propose('Candidate agrees with reserved sequence samples: '+digest([training,reserved]),'mathematics','IDENTITAS')
    status=discovery['status']
    outcome={'consistent_with_reserved_samples':'supports','counterexample_found':'refutes','no_candidate':'inconclusive'}[status]
    journal.evidence(sample_claim,digest(discovery),'exact finite differences and reserved samples',outcome)
    lesson=None; identity_claim=None
    if status=='consistent_with_reserved_samples':
        terms=_power_terms(discovery['candidate']['coefficients'])
        lesson=build_lesson(terms,reference,1,language)
        if not reproduce(lesson):
            raise ArithmeticError('Lesson reproduction failed')
        identity_claim=journal.propose('Equality of explicit polynomials: '+digest(lesson['inputs']),'mathematics','IDENTITAS')
        journal.evidence(identity_claim,lesson['lesson_sha256'],'coefficient comparison and exact grid proof',
                         'supports' if lesson['status']=='proved' else 'refutes')
    report=dict(protocol='identitas-polynomial-cycle-v1', identity=self_model(),
                plan=research_plan('Investigate a bounded polynomial relation'), discovery=discovery,
                sample_claim=journal.state(sample_claim), identity_claim=journal.state(identity_claim) if identity_claim else None,
                lesson=lesson, journal=journal.export(), sequence_law_proved=False,
                reference_authenticated=False, novelty_verified=False, external_review=False,
                automatic_publication=False, training_authorized=False, network_authorized=False)
    return dict(report,report_sha256=digest(report))
