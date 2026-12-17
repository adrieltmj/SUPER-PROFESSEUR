"""Offline quarantine of reviewed repair examples; never trains or exports SFT data."""
import hashlib
import hmac
from collections import defaultdict
from logos_code_execution_policy import canonical, sha, require_sha, verify_evidence

FIELDS = {'scope', 'family', 'prompt', 'answer', 'before', 'after', 'review_tag'}


def review_message(row):
    return b'logos-learning-v1\0' + canonical({k: v for k, v in row.items() if k != 'review_tag'})


def quarantine(rows, protected_prompts, protected_families, verifier_key, reviewer_key):
    """Trusted operator supplies protected manifest and separate keys.

    Review authenticates the exact example, not the truth of its explanation.
    Only verified failing-to-passing pairs on the same suite are accepted for review.
    """
    if (not isinstance(verifier_key, bytes) or not isinstance(reviewer_key, bytes)
            or min(len(verifier_key), len(reviewer_key)) < 32 or verifier_key == reviewer_key):
        raise ValueError('separate verifier and reviewer keys required')
    if not isinstance(rows, list) or len(rows) > 1000:
        raise ValueError('batch limit')
    protected_prompts, protected_families = set(protected_prompts), set(protected_families)
    for fingerprint in protected_prompts:
        require_sha(fingerprint)
    checked, consumed = [], set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != FIELDS:
            raise ValueError('invalid example schema')
        require_sha(row['scope'])
        for k, limit in [('family', 128), ('prompt', 8192), ('answer', 16384)]:
            if not isinstance(row[k], str) or not row[k].strip() or len(row[k].encode()) > limit:
                raise ValueError('invalid example text')
        require_sha(row['review_tag'])
        expected = hmac.new(reviewer_key, review_message(row), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(row['review_tag'], expected):
            raise ValueError('unauthenticated example review')
        results = []
        for phase in ('before', 'after'):
            item = row[phase]
            if not isinstance(item, dict) or set(item) != {'job', 'record', 'tag'}:
                raise ValueError('invalid evidence schema')
            results.append(verify_evidence(item['job'], item['record'], item['tag'], verifier_key, consumed))
        before, after = results
        if (before['passed'] or not after['passed'] or before['candidate'] == after['candidate']
                or row['before']['job']['suite'] != row['after']['job']['suite']
                or row['before']['job']['image'] != row['after']['job']['image']):
            raise ValueError('not a comparable failing-to-passing repair')
        prompt_id = sha(row['prompt'])
        checked.append({'scope': row['scope'], 'family': row['family'], 'prompt_sha256': prompt_id,
                        'answer_sha256': sha(row['answer']), 'example_sha256': sha(row),
                        'candidate': after['candidate']})
    answers = defaultdict(set)
    for item in checked:
        answers[item['prompt_sha256']].add(item['answer_sha256'])
    output, seen = [], set()
    for item in checked:
        reasons = []
        p, a = item['prompt_sha256'], item['answer_sha256']
        if p in protected_prompts or item['family'] in protected_families:
            reasons.append('protected_evaluation')
        if len(answers[p]) > 1:
            reasons.append('conflicting_answers')
        if (p, a) in seen:
            reasons.append('duplicate_example')
        seen.add((p, a))
        output.append({**item, 'status': 'blocked' if reasons else 'pending_review', 'reasons': reasons})
    return {'examples': output, 'training_authorized': False, 'corpus_modified': False}
