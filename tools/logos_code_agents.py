"""Deterministic coding-workflow coordinator. No execution or external writes."""
from dataclasses import dataclass, replace
import re

ROLES = ('ARCHITECT', 'CODER', 'DEBUGGER', 'TESTER', 'OPTIMIZER', 'REVIEWER')
SHA = re.compile(r'[0-9a-f]{64}')


def require_sha(value):
    if not isinstance(value, str) or not SHA.fullmatch(value):
        raise ValueError('invalid artifact digest')


@dataclass(frozen=True)
class State:
    base: str
    stage: str = 'ARCHITECT'
    candidate: str | None = None
    tested: str | None = None
    evidence: str | None = None
    retries: int = 0
    events: int = 0


def start(base):
    require_sha(base)
    return State(base)


def advance(state, role, artifact, *, passed=None, evidence=None, trusted_test=False):
    """Accept one event. trusted_test must be set by an external trusted verifier.

    A digest identifies evidence, but does not authenticate it. This coordinator
    does not itself run tests, invoke models, apply patches or authorize deployment.
    """
    if state.stage not in ROLES or role != state.stage or state.events >= 24:
        raise ValueError('unexpected transition or event limit')
    require_sha(artifact)
    if role != 'TESTER' and (passed is not None or evidence is not None or trusted_test):
        raise ValueError('test evidence only from TESTER')
    s = replace(state, events=state.events + 1)
    if role == 'ARCHITECT':
        return replace(s, stage='CODER')
    if role in ('CODER', 'DEBUGGER'):
        return replace(s, stage='TESTER', candidate=artifact, tested=None, evidence=None)
    if role == 'TESTER':
        if artifact != state.candidate or type(passed) is not bool or trusted_test is not True:
            raise ValueError('test result not bound to trusted candidate')
        require_sha(evidence)
        if not passed:
            retries = state.retries + 1
            return replace(s, stage='FAILED' if retries >= 3 else 'DEBUGGER', retries=retries, tested=None, evidence=None)
        return replace(s, stage='OPTIMIZER', tested=artifact, evidence=evidence)
    if role == 'OPTIMIZER':
        if artifact != state.candidate:
            return replace(s, stage='TESTER', candidate=artifact, tested=None, evidence=None)
        return replace(s, stage='REVIEWER')
    if artifact != state.candidate or artifact != state.tested or not state.evidence:
        raise ValueError('review requires matching tested candidate')
    return replace(s, stage='REVIEWED')
