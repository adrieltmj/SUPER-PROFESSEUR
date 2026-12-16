"""Offline cross-corpus screening; exact matches block, template matches need review."""
import re
import unicodedata
from collections import defaultdict
import hashlib
import json

TRAINING_ENABLED = False


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def normalize(text):
    if not isinstance(text,str) or not text.strip():
        raise ValueError('Missing corpus text')
    text=unicodedata.normalize('NFKC',text).casefold().replace('’',"'")
    return ' '.join(text.split())


def template(text):
    return re.sub(r'\d+(?:[.,]\d+)*', '#', normalize(text))


def screen(rows, historical):
    if not rows or not historical or any(not items for items in historical.values()):
        raise ValueError('Incomplete source inventory')
    if len({r['id'] for r in rows})!=len(rows):
        raise ValueError('Duplicate corrective ID')
    exact=defaultdict(set); shapes=defaultdict(set)
    for name,items in sorted(historical.items()):
        for item in items:
            for field in ('prompt','question'):
                if field in item:
                    s=normalize(item[field]); exact[s].add(name)
                    shapes[template(s)].add(name)
            if not any(field in item for field in ('prompt','question')):
                raise ValueError('Missing historical text')
    collisions=[]; review=[]
    for row in rows:
        if row['split'] not in ('train','feedback','transfer'):
            raise ValueError('Unknown corrective partition')
        texts=[normalize(row[k]) for k in ('prompt','question') if k in row]
        if not texts: raise ValueError('Missing corrective text')
        matched=set().union(*(exact.get(t,set()) for t in texts))
        near=set().union(*(shapes.get(template(t),set()) for t in texts))-matched
        if matched: collisions.append({'id':row['id'],'split':row['split'],'sources':sorted(matched)})
        if near: review.append({'id':row['id'],'split':row['split'],'sources':sorted(near)})
    return {'corrective_sha256':digest(rows),'historical_sha256':digest(historical),'source_counts':{k:len(v) for k,v in sorted(historical.items())},'exact_collisions':collisions,'template_review':review,'exact_overlap_free':not collisions,'manual_review_required':bool(review),'semantic_independence_verified':False,'historical_coverage_verified':False,'training_authorized':False}


def inventory():
    from .sapiens_v7_corpus import exclusions, generate
    from .sapiens_v6_reinforced import materials
    from .sapiens_v6_retention import probes
    from .sapiens_v4_cache import direct_rows
    from .sapiens_v5_retention import anchors
    excluded=exclusions()
    return {'prior_reserved_prompts':[{'prompt':p} for p in sorted(excluded['prompts'])],
            'prior_questions':[{'question':q} for q in sorted(excluded['questions'])],
            'v7_original':generate(), 'r1_active_positive':[x['row'] for x in materials()['positive']],
            'method_probes':probes(),'direct_training':direct_rows(),
            'replay_anchors':[r for rows in anchors().values() for r in rows]}


def audit():
    from .sapiens_v7_corrective_audit import MODULES, validate_partition
    rows=[r for module in MODULES for r in module.corpus()]
    validate_partition(rows)
    return screen(rows,inventory())
