"""Original multi-file repair fixtures. Run only bundled trusted sources."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

TASKS = [
    {
        'id': 'billing-cent-rounding',
        'prompt': 'Fix invoice totals: sum decimal price strings exactly, then round once to cents (half-even). Preserve the public total API and do not modify tests.',
        'files': {
            'money.py': 'def total_cents(values):\n    return sum(round(float(v)*100) for v in values)\n',
            'invoice.py': 'from money import total_cents\ndef total(items):\n    return total_cents([x["price"] for x in items])\n',
        },
        'patch': {'money.py': 'from decimal import Decimal, ROUND_HALF_EVEN\ndef total_cents(values):\n    total = sum(map(Decimal, values), Decimal(0))\n    return int((total*100).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))\n'},
        'checks': ['from invoice import total; assert total([{"price":"0.005"},{"price":"0.005"}]) == 1', 'from invoice import total; assert total([]) == 0', 'from invoice import total; assert total([{"price":"1.015"}]) == 102'],
    },
    {
        'id': 'cache-missing-zero',
        'prompt': 'Fix the service so cached zero is returned without loading again, while a missing key still invokes the loader. Preserve public interfaces.',
        'files': {
            'cache.py': 'class Cache:\n    def __init__(self): self.data={}\n    def get(self,key): return self.data.get(key)\n    def put(self,key,value): self.data[key]=value\n',
            'service.py': 'def fetch(cache,key,load):\n    value=cache.get(key)\n    if not value:\n        value=load(key); cache.put(key,value)\n    return value\n',
        },
        'patch': {'service.py': 'def fetch(cache,key,load):\n    value=cache.get(key)\n    if value is None:\n        value=load(key); cache.put(key,value)\n    return value\n'},
        'checks': ['from cache import Cache; from service import fetch; c=Cache(); c.put("a",0); assert fetch(c,"a",lambda k: 7)==0', 'from cache import Cache; from service import fetch; c=Cache(); assert fetch(c,"a",lambda k: 7)==7 and c.get("a")==7', 'from cache import Cache; from service import fetch; c=Cache(); c.put("a",5); assert fetch(c,"a",lambda k: 7)==5'],
    },
    {
        'id': 'event-replay',
        'prompt': 'Fix replay of events: apply each event id once, reject conflicting duplicate amounts, and keep the caller input unchanged. Preserve replay API.',
        'files': {
            'ledger.py': 'def unique_amounts(events):\n    return [v for k,v in events]\n',
            'replay.py': 'from ledger import unique_amounts\ndef replay(events): return sum(unique_amounts(events))\n',
        },
        'patch': {'ledger.py': 'def unique_amounts(events):\n    seen={}\n    for k,v in events:\n        if k in seen and seen[k]!=v: raise ValueError("conflicting event")\n        seen[k]=v\n    return list(seen.values())\n'},
        'checks': ['from replay import replay; a=[(1,3),(1,3),(2,-1)]; assert replay(a)==2 and a==[(1,3),(1,3),(2,-1)]', 'from replay import replay; assert replay([])==0', 'from replay import replay\ntry: replay([(1,2),(1,3)])\nexcept ValueError: pass\nelse: raise AssertionError("conflict accepted")'],
    },
]

def trusted_check(task, patched):
    files = dict(task['files'])
    if patched: files.update(task['patch'])
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for name, source in files.items():
            (root/name).write_text(source,encoding='utf-8')
        return [subprocess.run([sys.executable,'-B','-c',check],cwd=root,timeout=5,capture_output=True).returncode==0 for check in task['checks']]

def verify():
    report=[]
    for task in TASKS:
        before=trusted_check(task,False); after=trusted_check(task,True)
        if all(before) or not all(after): raise ValueError(task['id'])
        report.append({'id':task['id'],'starter_pass':sum(before),'reference_pass':sum(after),'total':len(after)})
    return {'scope':'public synthetic multi-file fixtures; not neural or independent benchmark','tasks':report,'qualified':False}

if __name__=='__main__': print(json.dumps(verify(),indent=2))
