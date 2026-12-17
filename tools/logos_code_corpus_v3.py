"""Build separate code SFT candidate plus scientific replay. Offline, no training."""
import argparse
import hashlib
import json
import random
from pathlib import Path
import logos14b_corpus_v2 as science
import logos_code_extreme_v1 as core
import logos_code_polyglot_v2 as poly
import logos_code_advanced_v3 as advanced

SOURCES=('code_core','code_polyglot','code_advanced')
COUNTS={'train':2728,'validation':671,'holdout':511}
POLY_SHA='59540b296b82770e4537c3b1c4e9aace902c53232fa20e5a7fa2030bfef9874c'

def load_rows():
    rows,_=science.load_rows()
    if science.sha(Path(poly.__file__).read_bytes())!=POLY_SHA:
        raise ValueError('polyglot source differs from tested version')
    for source,group in zip(SOURCES,(core.generate(),[r for r in poly.generate() if r['language']!='rust'],advanced.generate())):
        forms={s:set() for s in science.SPLITS}
        for r in group:
            s=r['split']; forms[s].add(r['family'])
            rows[s].append(dict(id=science.sha(science.canonical(r['prompt']).encode()),source=source,family=r['family'],split=s,messages=[{'role':'user','content':r['prompt']},{'role':'assistant','content':r['answer']}]))
        if forms['holdout']&(forms['train']|forms['validation']):
            raise ValueError('heldout family leakage')
    seen=set()
    for i,(s,group) in enumerate(rows.items()):
        if len(group)!=COUNTS[s]: raise ValueError('count mismatch')
        for r in group:
            if r['id'] in seen: raise ValueError('duplicate prompt')
            seen.add(r['id'])
        random.Random(1412+i).shuffle(group)
    return rows

def build(out,base):
    from transformers import AutoTokenizer
    rows=load_rows()
    tok=AutoTokenizer.from_pretrained(base,local_files_only=True,trust_remote_code=False)
    stats=science.preflight(rows,tok)
    out.mkdir(parents=True,exist_ok=False)
    manifest={'schema':'logos14b-code-v3-sft-1','scope':'synthetic curriculum; not independent qualification','splits':{}}
    for s,group in rows.items():
        data=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in group).encode()
        (out/(s+'.jsonl')).write_bytes(data)
        manifest['splits'][s]={'sha256':hashlib.sha256(data).hexdigest(),**stats[s]}
    (out/'manifest.json').write_text(json.dumps(manifest,sort_keys=True,indent=2),encoding='utf-8')
    print(json.dumps(manifest,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('out',type=Path); p.add_argument('--base',required=True,type=Path)
    a=p.parse_args(); build(a.out,a.base)
