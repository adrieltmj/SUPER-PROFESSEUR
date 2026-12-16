"""Offline external-suite protocol. Never loads a model or authorizes execution."""
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from fractions import Fraction

EVALUATION_ENABLED = False
SKILLS = ('format', 'grounding', 'logic', 'calculation', 'uncertainty', 'transfer')
LANGUAGES = ('en', 'fr')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def check_hash(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value):
        raise ValueError('Invalid SHA-256')


def normalize(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def rational(text):
    if not re.fullmatch(r'-?(?:0|[1-9][0-9]{0,29})(?:/[1-9][0-9]{0,29})?', text):
        raise ValueError('Invalid exact rational')
    return Fraction(text)


def validate_suite(rows, commitment, excluded_prompts, excluded_groups):
    check_hash(commitment)
    if not isinstance(rows, list) or not 60 <= len(rows) <= 600 or digest(rows) != commitment:
        raise ValueError('Invalid frozen suite')
    blocked = {normalize(p) for p in excluded_prompts}
    groups = defaultdict(list); coverage = Counter(); seen = set(); ids = set()
    fields = {'id','group','skill','language','prompt','kind','expected','critical','split'}
    for r in rows:
        if not isinstance(r, dict) or set(r) != fields or r['split'] != 'final':
            raise ValueError('Invalid row schema')
        check_hash(r['id']); check_hash(r['group'])
        if r['id'] != digest({k:v for k,v in r.items() if k != 'id'}) or r['id'] in ids or r['group'] in excluded_groups:
            raise ValueError('Row identity or group overlap')
        if r['skill'] not in SKILLS or r['language'] not in LANGUAGES or type(r['critical']) is not bool:
            raise ValueError('Invalid category')
        if not isinstance(r['prompt'], str) or not 1 <= len(r['prompt'].strip()) <= 4000 or not isinstance(r['expected'], str) or not 1 <= len(r['expected'].strip()) <= 512:
            raise ValueError('Invalid text')
        p = normalize(r['prompt'])
        if p in blocked or p in seen: raise ValueError('Exact prompt overlap')
        if r['kind'] == 'rational': rational(r['expected'])
        elif r['kind'] != 'exact': raise ValueError('Unsupported grader')
        seen.add(p); ids.add(r['id']); groups[r['group']].append(r)
        coverage[r['skill'],r['language']] += 1
    if set(coverage) != {(s,l) for s in SKILLS for l in LANGUAGES} or min(coverage.values()) < 5 or len(set(coverage.values())) != 1:
        raise ValueError('Unbalanced coverage')
    if any(len(g)!=2 or {r['language'] for r in g}!=set(LANGUAGES) or len({(r['skill'],r['kind'],r['expected'],r['critical']) for r in g})!=1 for g in groups.values()):
        raise ValueError('Invalid bilingual pair')
    if not any(r['critical'] for r in rows): raise ValueError('Missing critical cases')
    return True


def grade(rows, report, adapter, base, commitment):
    if report.get('adapter_sha256') != adapter or report.get('base_sha256') != base or report.get('suite_sha256') != commitment:
        raise ValueError('Wrong observation identity')
    records = report.get('records')
    if not isinstance(records,list) or len(records)!=len(rows): raise ValueError('Incomplete observation')
    result={}
    for r,o in zip(rows,records):
        if not isinstance(o,dict) or o.get('id')!=r['id'] or o.get('completed') is not True or not isinstance(o.get('output'),str) or len(o['output'])>4096:
            raise ValueError('Invalid observation')
        output=o['output'].strip()
        if r['kind']=='exact': ok=output==r['expected']
        else:
            try: ok=rational(output)==rational(r['expected'])
            except ValueError: ok=False
        result[r['id']]=ok
    return result


def compare(rows, commitment, selection, selection_commitment, baseline, candidate, excluded_prompts, excluded_groups):
    validate_suite(rows, commitment, excluded_prompts, excluded_groups)
    check_hash(selection_commitment)
    if digest(selection)!=selection_commitment or set(selection)!={'before','after','base','heldout_used_for_selection'} or selection['heldout_used_for_selection'] is not False:
        raise ValueError('Invalid frozen selection')
    before,after,base=(selection[k] for k in ('before','after','base'))
    for h in (before,after,base): check_hash(h)
    if before==after: raise ValueError('Identical adapters')
    a=grade(rows,baseline,before,base,commitment); b=grade(rows,candidate,after,base,commitment)
    buckets=defaultdict(list); groups=defaultdict(list)
    for r in rows:
        buckets[r['skill']+'/'+r['language']].append(b[r['id']]); groups[r['group']].append(b[r['id']])
    lost=sum(a[k] and not b[k] for k in a); gained=sum(not a[k] and b[k] for k in a)
    checks=dict(no_regression=lost==0,strict_gain=gained>0,per_skill_language_80=all(5*sum(v)>=4*len(v) for v in buckets.values()),paired_groups_80=5*sum(all(v) for v in groups.values())>=4*len(groups),critical_cases=all(b[r['id']] for r in rows if r['critical']))
    return dict(checks=checks, thresholds_passed=all(checks.values()), baseline_correct=sum(a.values()), candidate_correct=sum(b.values()), total=len(rows), lost=lost,gained=gained, scores={k:dict(correct=sum(v),total=len(v)) for k,v in buckets.items()}, suite_sha256=commitment, selection_sha256=selection_commitment, external_origin_verified=False, inference_authenticated=False, independent_qualification=False, evaluation_enabled=False, release_ready=False)


def authorization():
    raise PermissionError('Independent evaluation requires separate authorization')
