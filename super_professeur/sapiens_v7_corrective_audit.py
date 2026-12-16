"""Locked offline integration of the six corrective corpora, not a trainer."""
from collections import Counter
from copy import deepcopy
from . import (sapiens_v7_format_mastery, sapiens_v7_grounding, sapiens_v7_logic,
               sapiens_v7_calculation, sapiens_v7_uncertainty, sapiens_v7_generalization)
from .sapiens_v7_corrective_qualification import digest, normalize
from .sapiens_v7_corrective_retention import corrective_suite

MODULES = (sapiens_v7_format_mastery, sapiens_v7_grounding, sapiens_v7_logic,
           sapiens_v7_calculation, sapiens_v7_uncertainty, sapiens_v7_generalization)
SIZES = {'train': 688, 'feedback': 208, 'transfer': 64}
TRAINING_ENABLED = False


def validate_partition(rows):
    if Counter(r['split'] for r in rows) != SIZES:
        raise ValueError('Incorrect split sizes')
    for field in ('id', 'prompt'):
        values = [normalize(r[field]) if field == 'prompt' else r[field] for r in rows]
        if len(set(values)) != len(rows):
            raise ValueError('Duplicate row or normalized prompt')
    for r in rows:
        if r['id'] != digest({k:v for k,v in r.items() if k != 'id'}):
            raise ValueError('Changed row identity')
    groups = {}
    for r in rows:
        if groups.setdefault(r['group'], r['split']) != r['split']:
            raise ValueError('Group leakage')
    if Counter((r['split'],r['language']) for r in rows) != {
        (split,language):count//2 for split,count in SIZES.items() for language in ('en','fr')
    }:
        raise ValueError('Language imbalance')


def build_plan():
    rows=[]; stages=[]
    for module in MODULES:
        audit=module.audit()
        current=module.corpus()
        if audit['corpus_sha256'] != digest(current):
            raise ValueError('Corpus commitment mismatch')
        for row in current:
            result=module.grade(row,row['chosen'])
            if (result if type(result) is bool else result['correct']) is not True:
                raise ValueError('Invalid target')
        rows.extend(current)
        stages.append({'version':module.VERSION,'corpus_sha256':digest(current),
                       'train_ids':[r['id'] for r in current if r['split']=='train']})
    validate_partition(rows)
    partitions={k:[r for r in rows if r['split']==k] for k in SIZES}
    retained, grader=corrective_suite()
    if retained != partitions['feedback'] or not all(grader(r,r['chosen']) for r in retained):
        raise ValueError('Retention suite mismatch')
    if [i for s in stages for i in s['train_ids']] != [r['id'] for r in partitions['train']]:
        raise ValueError('Non-training exposure')
    manifest={'version':'v7-corrective-audit-1','sizes':dict(SIZES),'stages':stages,
              'partition_sha256':{k:digest(v) for k,v in partitions.items()},
              'exact_internal_overlap':0,'historical_overlap_checked':False,
              'semantic_independence_verified':False,'tokenizer_checked':False,
              'training_enabled':False,'training_performed':False,
              'trainer_integrated':False,'independent_qualification':False,'release_ready':False}
    return {'manifest':manifest,'manifest_sha256':digest(manifest),
            'training_examples':deepcopy(partitions['train'])}


def authorization():
    raise PermissionError('Corrective training requires separate authorization')
