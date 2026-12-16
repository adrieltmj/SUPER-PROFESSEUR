"""Read-only audit of the pinned V7 diagnostic; never a qualification authority."""
import hashlib
import io
import json
import re
import zipfile

ARCHIVE_SHA = 'df82f33d62683ea5f11bd0675710db9971c7abd4faec7501a9ec77ac75a2012f'
RUN_ID = '49770448514'
COMMIT = 'b89f77d3ceee8ebaaa55cdeb0b011a57d5cf8fcf'
FAMILIES = ('flow','inventory','net_revenue','percentage','capacity','uncertainty','weighted_mean')
MEMBERS = {'feedback.json','diagnostic.json','baseline.json','historical-readiness.json'}


def _object(pairs):
    obj = {}
    for k,v in pairs:
        if k in obj:
            raise ValueError('duplicate JSON key')
        obj[k] = v
    return obj


def _score(row, total):
    if (type(row) is not dict or type(row.get('total')) is not int or row['total'] != total
            or type(row.get('correct')) is not int or not 0 <= row['correct'] <= total):
        raise ValueError('invalid score')
    return row['correct']


def _records(report, adapter, total):
    if (type(report) is not dict or set(report) != {'suite_sha256','adapter_sha256','records'}
            or report['adapter_sha256'] != adapter or type(report['suite_sha256']) is not str
            or not re.fullmatch('[0-9a-f]{64}',report['suite_sha256'])
            or type(report['records']) is not list or len(report['records']) != total):
        raise ValueError('invalid observations')
    ids = set()
    for row in report['records']:
        if (type(row) is not dict or set(row) != {'id','completed','output'} or row['completed'] is not True
                or type(row['id']) is not str or not re.fullmatch('[0-9a-f]{64}',row['id'])
                or row['id'] in ids or type(row['output']) is not str or not row['output'].strip()
                or len(row['output']) > 1024):
            raise ValueError('invalid observation record')
        ids.add(row['id'])


def _audit(d, f, b):
    if d['run_id'] != RUN_ID or d['commit_sha'] != COMMIT or d['complete'] is not True:
        raise ValueError('wrong diagnostic identity')
    for key in ('training_performed','qualification_performed','training_enabled','evaluation_enabled','release_ready'):
        if d[key] is not False:
            raise ValueError('unexpected activation')
    if d['weights_unchanged'] is not True or type(d['optimizer_steps']) is not int or d['optimizer_steps'] != 0:
        raise ValueError('unexpected weight update')
    adapter = d['initial_adapter_sha256']
    if type(adapter) is not str or not re.fullmatch('[0-9a-f]{64}',adapter):
        raise ValueError('invalid adapter')
    _records(f['observations'],adapter,56)
    _records(b['development'],adapter,56)
    _records(b['methods'],adapter,20)
    scores = f['scores']
    if scores != d['feedback_scores']:
        raise ValueError('score receipt mismatch')
    expected = {'overall','en','fr'} | set(FAMILIES) | {f'{k}/{l}' for k in FAMILIES for l in ('en','fr')}
    if set(scores) != expected:
        raise ValueError('coverage mismatch')
    overall = _score(scores['overall'],56)
    for family in FAMILIES:
        if _score(scores[family],8) != sum(_score(scores[f'{family}/{l}'],4) for l in ('en','fr')):
            raise ValueError('family score mismatch')
    for lang in ('en','fr'):
        if _score(scores[lang],28) != sum(_score(scores[f'{k}/{lang}'],4) for k in FAMILIES):
            raise ValueError('language score mismatch')
    if overall != sum(scores[k]['correct'] for k in FAMILIES):
        raise ValueError('overall score mismatch')
    s = b['summary']
    if s['adapter_sha256'] != adapter or type(s['step']) is not int or s['step'] != 0:
        raise ValueError('baseline lineage mismatch')
    development = _score(s['development'],56)
    methods = _score(s['methods'],20)
    return dict(run_id=RUN_ID, commit_sha=COMMIT, model=d['model'],
                feedback=dict(correct=overall,total=56), development=dict(correct=development,total=56),
                methods=dict(correct=methods,total=20), observed_records=132,
                scores_independently_regraded=False, independent_validation=False,
                runtime_matches_historical_r1=d['runtime_matches_historical_r1'] is True,
                blockers=['independent_external_suite_missing','new_candidate_evidence_missing',
                          'separate_evaluation_authorization_required','independent_review_missing'],
                training_performed=False, model_calls=0, qualification_performed=False,
                release_ready=False, automatic_promotion=False)


def audit_archive(blob):
    """Accept only the archived, pinned CPU diagnostic; do not extract files."""
    if type(blob) is not bytes or len(blob)>100000 or hashlib.sha256(blob).hexdigest()!=ARCHIVE_SHA:
        raise ValueError('archive commitment mismatch')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        if len(z.infolist()) != len(MEMBERS) or set(z.namelist()) != MEMBERS or any(i.file_size>100000 for i in z.infolist()):
            raise ValueError('invalid archive members')
        d,f,b=(json.loads(z.read(n),object_pairs_hook=_object) for n in ('diagnostic.json','feedback.json','baseline.json'))
    return dict(_audit(d,f,b), archive_sha256=ARCHIVE_SHA, archive_integrity_verified=True)
