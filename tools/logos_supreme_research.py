"""Operator-controlled research session: signed observations and bounded discovery."""
from copy import deepcopy
import hashlib
import hmac
from logos_code_execution_policy import canonical, sha, require_sha
from logos_code_reasoning import assess, signing_message
from logos_scientific_discovery import discover


def dataset_message(plan, observations, dataset):
    return b'logos-research-dataset-v1\0' + canonical([sha(plan), sha(observations), dataset])


class ResearchSession:
    """Trusted single-process companion to CodingSession; never runs experiments."""
    def __init__(self, plan, budget, verifier_key):
        if not isinstance(verifier_key, bytes) or len(verifier_key) < 32:
            raise ValueError('invalid verifier key')
        self._plan = deepcopy(plan)
        self._budget, self._key = budget, verifier_key
        self._observations = []
        empty_tag = hmac.new(self._key, signing_message(self._plan, []), hashlib.sha256).hexdigest()
        self._report = assess(self._plan, [], empty_tag, self._key, budget=budget)
        self._discovery = None

    def status(self):
        return {'reasoning': deepcopy(self._report), 'discovery': deepcopy(self._discovery),
                'physical_validation': False, 'teaching_as_fact_authorized': False,
                'training_authorized': False}

    def accept_observation(self, observations, tag):
        """Require the recommended next check and a signed cumulative history."""
        rows = deepcopy(observations)
        if (self._discovery is not None or not isinstance(rows, list)
                or len(rows) != len(self._observations)+1
                or rows[:-1] != self._observations or not isinstance(rows[-1], dict)
                or self._report['next_check'] is None
                or rows[-1].get('id') != self._report['next_check']):
            raise ValueError('unexpected observation or frozen session')
        report = assess(self._plan, rows, tag, self._key, budget=self._budget)
        self._observations, self._report = rows, report
        return self.status()

    def evaluate_dataset(self, dataset, tag):
        """One signed dataset evaluation per session; no adaptive holdout retries."""
        if self._discovery is not None or self._report['next_check'] is not None:
            raise ValueError('finish planned checks before one-time discovery')
        require_sha(tag)
        data = deepcopy(dataset)
        if not isinstance(data, dict) or set(data) != {'inputs', 'output', 'training', 'holdout'}:
            raise ValueError('invalid dataset schema')
        expected = hmac.new(self._key, dataset_message(self._plan, self._observations, data), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(tag, expected):
            raise ValueError('unauthenticated dataset')
        report = discover(**data)
        self._discovery = {'dataset_sha256': sha(data), 'report': report}
        return self.status()
