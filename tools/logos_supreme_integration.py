"""Operator-controlled coding session: proposals and external test evidence only."""
from copy import deepcopy
from logos_code_agents import start, advance
from logos_code_context import select_context
from logos_code_neural_bridge import propose, EDIT_ROLES
from logos_code_integration import project_digest
from logos_code_engineering import validate_path
from logos_code_execution_policy import make_job, verify_evidence, require_sha


class CodingSession:
    """Single-process trusted controller, not a sandbox or authorization boundary."""
    def __init__(self, files, task, allowed, writable, suite, image, verifier_key):
        self._files = dict(files)
        self._state = start(project_digest(self._files))
        self._allowed = tuple(allowed)
        self._writable = tuple(writable)
        for path in self._allowed + self._writable:
            validate_path(path)
        if (len(set(self._allowed)) != len(self._allowed) or
                len(set(self._writable)) != len(self._writable) or
                not set(self._writable) <= set(self._allowed) or
                set(self._allowed) - self._files.keys() - set(self._writable)):
            raise ValueError('invalid operator scope')
        require_sha(suite)
        make_job(self._state.base, suite, image)
        self._suite, self._image, self._task = suite, image, task
        if not isinstance(verifier_key, bytes) or len(verifier_key) < 32:
            raise ValueError('invalid verifier key')
        self._key = verifier_key
        self._calls = 0
        self._pending = None
        self._consumed = set()
        self._review = None
        self._busy = False

    def status(self):
        return {'stage': self._state.stage, 'candidate': project_digest(self._files),
                'retries': self._state.retries, 'events': self._state.events,
                'test_pending': self._pending is not None, 'model_calls': self._calls,
                'review_pending': self._review is not None,
                'ready_for_release': False}

    def files(self):
        return dict(self._files)

    def model_step(self, backend):
        if self._busy or self._review is not None:
            raise ValueError('session busy or awaiting operator review')
        role = self._state.stage
        if role not in ('ARCHITECT', 'CODER', 'DEBUGGER', 'OPTIMIZER', 'REVIEWER'):
            raise ValueError('model cannot act in current stage')
        if self._calls >= 24:
            raise ValueError('model call budget exhausted')
        self._calls += 1
        writable = self._writable if role in EDIT_ROLES else ()
        allowed = [p for p in self._allowed if p in self._files]
        context = select_context(self._files, role, self._task, allowed, writable)
        self._busy = True
        try:
            candidate, report = propose(dict(self._files), role, self._task,
                                        context['selected'], writable, backend)
        finally:
            self._busy = False
        artifact = project_digest(candidate)
        static = report['static_report']
        if static is not None and not static['static_gate_passed']:
            return {'accepted': False, 'report': report, 'status': self.status()}
        if role in ('CODER', 'DEBUGGER') and artifact == project_digest(self._files):
            return {'accepted': False, 'report': report, 'status': self.status()}
        if role == 'REVIEWER':
            self._review = artifact
            return {'accepted': True, 'report': report, 'status': self.status()}
        new_state = advance(self._state, role, artifact)
        self._files, self._state = candidate, new_state
        return {'accepted': True, 'report': report, 'status': self.status()}

    def operator_review(self, candidate, *, approved):
        """Trusted operator verdict, never supplied by the model backend."""
        if (self._busy or self._state.stage != 'REVIEWER' or self._review is None
                or candidate != self._review or candidate != project_digest(self._files)
                or type(approved) is not bool):
            raise ValueError('no matching pending review')
        if approved:
            self._state = advance(self._state, 'REVIEWER', candidate)
        self._review = None
        return self.status()

    def test_job(self):
        if self._state.stage != 'TESTER' or self._pending is not None:
            raise ValueError('not awaiting a new test job')
        if project_digest(self._files) != self._state.candidate:
            raise ValueError('candidate changed')
        self._pending = make_job(self._state.candidate, self._suite, self._image)
        return deepcopy(self._pending)

    def accept_test(self, record, tag):
        if self._state.stage != 'TESTER' or self._pending is None:
            raise ValueError('no pending test job')
        if project_digest(self._files) != self._state.candidate:
            raise ValueError('candidate changed')
        consumed = set(self._consumed)
        result = verify_evidence(self._pending, record, tag, self._key, consumed)
        next_state = advance(self._state, 'TESTER', result['candidate'],
                             passed=result['passed'], evidence=result['evidence_sha256'],
                             trusted_test=True)
        self._state, self._consumed, self._pending = next_state, consumed, None
        return self.status()
