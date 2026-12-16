"""Offline postprocessing of completed V7 observations, never neural inference."""
import hashlib
import json
import re
from .sapiens_v7_guard_integration import evaluate_reviewed

HASH = re.compile(r'[0-9a-f]{64}')
REVIEW_FIELDS = {'question', 'requirements', 'evidence', 'quantity_fields', 'allow_percent'}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def _hash(value):
    return isinstance(value, str) and HASH.fullmatch(value) is not None


def postprocess(report, *, suite_sha256, adapter_sha256, expected_ids, reviewed):
    """Consume the existing observed() envelope; reviewed data must be external.

    Expected hashes and ordered IDs are supplied by a trusted caller, not the
    model. Matching identity fields alone does not authenticate a report.
    Never modify raw records, grade a neural answer or invoke a provider.
    """
    if (not _hash(suite_sha256) or not _hash(adapter_sha256)
            or type(expected_ids) not in (list, tuple) or not 1 <= len(expected_ids) <= 512
            or any(not _hash(i) for i in expected_ids) or len(set(expected_ids)) != len(expected_ids)):
        raise ValueError('invalid expected identity')
    if (type(report) is not dict or set(report) != {'suite_sha256','adapter_sha256','records'}
            or report['suite_sha256'] != suite_sha256 or report['adapter_sha256'] != adapter_sha256
            or type(report['records']) is not list or len(report['records']) != len(expected_ids)):
        raise ValueError('observation identity mismatch')
    if type(reviewed) is not dict or any(k not in expected_ids for k in reviewed):
        raise ValueError('invalid review scope')
    for record, ident in zip(report['records'], expected_ids):
        if (type(record) is not dict or set(record) != {'id','completed','output'}
                or record['id'] != ident or record['completed'] is not True
                or type(record['output']) is not str or not record['output'].strip()
                or len(record['output']) > 1024):
            raise ValueError('invalid observation')
    for review in reviewed.values():
        if (type(review) is not dict or set(review) != REVIEW_FIELDS
                or type(review['question']) is not str or not 1 <= len(review['question']) <= 2000
                or not review['question'].strip() or type(review['allow_percent']) is not bool):
            raise ValueError('invalid review envelope')
    original_hash = digest(report)
    results = []
    for record in report['records']:
        ident, raw = record['id'], record['output']
        review = reviewed.get(ident)
        outcome = (evaluate_reviewed(raw=raw, **review) if review is not None else
                   dict(status='abstain', reason='external_review_required'))
        results.append(dict(id=ident, raw_output=raw, raw_sha256=digest(raw),
                            assisted=outcome))
    if digest(report) != original_hash:
        raise RuntimeError('raw observations changed')
    return dict(suite_sha256=suite_sha256, adapter_sha256=adapter_sha256,
                observations_sha256=original_hash, records=results,
                reviewed_count=len(reviewed),
                candidate_count=sum(r['assisted']['status']=='candidate' for r in results),
                source_authenticated=False, semantic_verified=False,
                neural_score_changed=False, model_calls=0, training_performed=False,
                qualification_performed=False, eligible_for_teaching_as_fact=False)
