"""Compare two completed ADRIEL runs by question ID without running a model."""
import json
from pathlib import Path
from .athena_adriel import correct, generate


def compare(base,adriel):
    rows=generate()['holdout']
    ids={r['id'] for r in rows}
    if len(ids)!=72 or any(type(a) is not dict or set(a)!=ids or
                           not all(isinstance(x,str) for x in a.values()) for a in (base,adriel)):
        raise ValueError('Deux séries complètes de 72 réponses sont requises')
    results={}
    groups={}
    for r in rows:
        key=r['id']
        before,after=(correct(a[key],r['expected'],[]) for a in (base,adriel))
        label=('both_wrong','gain','regression','both_right')[2*int(before)+int(after)]
        results[key]=label
        for group in ('total',r['target']):
            s=groups.setdefault(group,dict(n=0,base=0,adriel=0,gain=0,regression=0,both_wrong=0,both_right=0))
            s['n']+=1
            s['base']+=int(before)
            s['adriel']+=int(after)
            s[label]+=1
    return dict(scores=groups,per_question=results,mastery_certified=False)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    args=parser.parse_args()
    print(json.dumps(compare(*(json.loads((args.folder/(n+'.json')).read_text(encoding='utf8'))
                             for n in ('base','adriel'))),indent=2))
