"""Offline preflight for a future blind evaluation; never authorizes execution."""
from collections import Counter, defaultdict
import hashlib
import json
import re

STRATA = ('arithmetic','science','semantics','composition','robustness','retention','direct')
HASH = re.compile(r'[0-9a-f]{64}')


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def _hash(value):
    if type(value) is not str or not HASH.fullmatch(value):
        raise ValueError('invalid commitment')


def _text(value):
    return type(value) is str and bool(value.strip()) and len(value) <= 4096


def _normalize(value):
    return ' '.join(value.casefold().split())


def prepare(rows, *, suite_sha256, baseline_sha256, candidate_sha256, runtime_sha256, review_sha256):
    """Freeze a proposed suite and strip answer fields from inference payloads.

    Review commitment is only a reference, not proof of independent review.
    Existing native external_suite and authorization gates remain mandatory.
    """
    for value in (suite_sha256, baseline_sha256, candidate_sha256, runtime_sha256, review_sha256):
        _hash(value)
    if baseline_sha256 == candidate_sha256:
        raise ValueError('candidate must differ from baseline')
    if type(rows) is not list or not 56 <= len(rows) <= 512 or digest(rows) != suite_sha256:
        raise ValueError('invalid suite commitment')
    coverage = Counter(); groups = defaultdict(list); ids = set(); prompts = set(); questions = set()
    critical = 0; payload = []
    required = {'id','group','question','prompt','expected','split','stratum','language','kind','critical'}
    for row in rows:
        if type(row) is not dict or not required <= set(row) or set(row)-required-{'chosen'}:
            raise ValueError('invalid row schema')
        if any(not _text(row[k]) for k in required-{'critical'}) or type(row['critical']) is not bool:
            raise ValueError('invalid row field')
        if row['split'] != 'final' or row['stratum'] not in STRATA or row['language'] not in ('en','fr') or row['kind'] not in ('indexed','rational','exact'):
            raise ValueError('invalid row scope')
        if row['kind'] == 'indexed' and not _text(row.get('chosen')):
            raise ValueError('missing indexed target')
        if row['id'] != digest({k:v for k,v in row.items() if k != 'id'}):
            raise ValueError('row commitment mismatch')
        p,q = _normalize(row['prompt']),_normalize(row['question'])
        if row['id'] in ids or p in prompts or q in questions:
            raise ValueError('duplicate row')
        ids.add(row['id']); prompts.add(p); questions.add(q)
        bucket = (row['stratum'],row['language']); coverage[bucket] += 1
        groups[row['group']].append(bucket); critical += row['critical']
        payload.append({'id':row['id'],'prompt':row['prompt']})
    if set(coverage) != {(s,l) for s in STRATA for l in ('en','fr')} or min(coverage.values()) < 4 or len(set(coverage.values())) != 1:
        raise ValueError('unbalanced suite')
    if not critical or any(len(g)!=2 or g[0]!=g[1] for g in groups.values()):
        raise ValueError('invalid paired groups or critical coverage')
    manifest = dict(version='socrates-blind-preflight-v1', suite_sha256=suite_sha256,
                    baseline_sha256=baseline_sha256, candidate_sha256=candidate_sha256,
                    runtime_sha256=runtime_sha256, review_sha256=review_sha256,
                    prompt_payload_sha256=digest(payload), ordered_ids=[r['id'] for r in payload],
                    total=len(rows), group_count=len(groups), critical_count=critical,
                    thresholds=dict(min_bucket_percent=80,min_complete_group_percent=80,
                                    max_previous_correct_losses=0,min_new_correct=1,max_critical_failures=0),
                    external_suite_validated=False, independent_review_verified=False,
                    semantic_independence_verified=False, execution_authorized=False,
                    qualification_performed=False, release_ready=False)
    return dict(manifest=manifest, manifest_sha256=digest(manifest), inference_payload=payload)
