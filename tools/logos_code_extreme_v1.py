"""LOGOS CODE EXTREME phase 1: original executable coding curriculum.
Only runs trusted reference and deliberately faulty snippets authored here.
Never use this process to execute arbitrary model-generated code.
"""
import argparse
import hashlib
import json
import random
import sqlite3
from pathlib import Path

TRAIN=("stable_unique","clamp","frequency","off_by_one","sorted_merge","sql_aggregate")
HOLDOUT=("interval_union","sql_left_join")

def make(f,k,rng):
    cases=[]
    language="python"
    if f=="stable_unique":
        prompt=f"Écris unique_{k}(values) en Python : supprime les doublons d'entiers en conservant leur premier ordre, sans modifier l'entrée."
        name=f"unique_{k}"
        code=f"def {name}(values):\n    return list(dict.fromkeys(values))"
        bad=f"def {name}(values):\n    return sorted(set(values))"
        cases=[([[3,1,3,2,1]],[3,1,2]),([[]],[]),([[k,k,-k]], [k,-k])]
    elif f=="clamp":
        name=f"clamp_{k}"
        prompt=f"Implémente {name}(value, low, high) pour des entiers avec low <= high. Renvoie la valeur bornée, bornes incluses."
        code=f"def {name}(value, low, high):\n    return min(high, max(low, value))"
        bad=f"def {name}(value, low, high):\n    return max(low, value)"
        cases=[([k+10,k,k+3],k+3),([k-1,k,k+3],k),([k+1,k,k+3],k+1),([k,k,k],k)]
    elif f=="frequency":
        name=f"counts_{k}"
        prompt=f"Implémente {name}(items), qui renvoie un dictionnaire entier -> nombre d'occurrences. Gère la liste vide."
        code=f"def {name}(items):\n    out = {{}}\n    for item in items:\n        out[item] = out.get(item, 0) + 1\n    return out"
        bad=f"def {name}(items):\n    return {{x: 1 for x in items}}"
        cases=[([[k,-k,k]],{k:2,-k:1}),([[]],{}),([[0,0,0]],{0:3})]
    elif f=="off_by_one":
        name=f"prefix_{k}"
        bad=f"def {name}(values, n):\n    return sum(values[:n+1])"
        prompt=f"Corrige ce code : il doit sommer exactement les n premiers éléments (0 <= n <= len(values)).\n{bad}"
        code=f"def {name}(values, n):\n    return sum(values[:n])"
        cases=[([[k,2,3],0],0),([[k,2,3],1],k),([[k,2,3],3],k+5),([[],0],0)]
    elif f=="sorted_merge":
        name=f"merge_{k}"
        prompt=f"Implémente {name}(a,b) : fusionne deux listes d'entiers déjà triées, en temps O(len(a)+len(b)), conserve tous les doublons et ne modifie pas les entrées."
        code=f"def {name}(a,b):\n    i=j=0\n    out=[]\n    while i<len(a) and j<len(b):\n        if a[i]<=b[j]:\n            out.append(a[i]); i+=1\n        else:\n            out.append(b[j]); j+=1\n    return out+a[i:]+b[j:]"
        bad=f"def {name}(a,b):\n    return a+b"
        cases=[([[-k,2],[0,2,k+3]],[-k,0,2,2,k+3]),([[],[k]],[k]),([[k],[]],[k]),([[],[]],[])]
    elif f=="interval_union":
        name=f"union_{k}"
        prompt=f"Implémente {name}(intervals) : fusionne les intervalles fermés [a,b] avec a<=b qui se chevauchent ou se touchent, retourne des listes triées, sans modifier l'entrée."
        code=f"def {name}(intervals):\n    out=[]\n    for a,b in sorted(intervals):\n        if out and a<=out[-1][1]:\n            out[-1][1]=max(out[-1][1],b)\n        else:\n            out.append([a,b])\n    return out"
        bad=f"def {name}(intervals):\n    return sorted(intervals)"
        cases=[([[[k+2,k+5],[k,k+2],[k+8,k+9]]],[[k,k+5],[k+8,k+9]]),([[]],[]),([[[k,k+4],[k+1,k+2]]],[[k,k+4]])]
    elif f=="sql_aggregate":
        language="sql"; name="query"
        table=f"sales_{k}"
        prompt=f"SQL SQLite : table {table}(category TEXT, amount INTEGER NOT NULL). Renvoie category et somme amount pour chaque catégorie, dans l'ordre alphabétique."
        code=f"SELECT category, SUM(amount) FROM {table} GROUP BY category ORDER BY category"
        bad=f"SELECT category, COUNT(amount) FROM {table} GROUP BY category ORDER BY category"
        cases=[(f"CREATE TABLE {table}(category TEXT, amount INTEGER NOT NULL); INSERT INTO {table} VALUES ('B',2),('A',{k}),('A',3);",[["A",k+3],["B",2]]),(f"CREATE TABLE {table}(category TEXT, amount INTEGER NOT NULL);",[])]
    elif f=="sql_left_join":
        language="sql"; name="query"
        u=f"users_{k}"; o=f"orders_{k}"
        prompt=f"SQL SQLite : {u}(id INTEGER PRIMARY KEY), {o}(id INTEGER PRIMARY KEY,user_id INTEGER). Renvoie chaque utilisateur et son nombre de commandes (zéro inclus), triés par id."
        code=f"SELECT u.id, COUNT(o.id) FROM {u} u LEFT JOIN {o} o ON o.user_id=u.id GROUP BY u.id ORDER BY u.id"
        bad=f"SELECT u.id, COUNT(*) FROM {u} u LEFT JOIN {o} o ON o.user_id=u.id GROUP BY u.id ORDER BY u.id"
        schema=f"CREATE TABLE {u}(id INTEGER PRIMARY KEY); CREATE TABLE {o}(id INTEGER PRIMARY KEY,user_id INTEGER);"
        cases=[(schema+f" INSERT INTO {u} VALUES (1),(2); INSERT INTO {o} VALUES (1,1),(2,1);",[[1,2],[2,0]]),(schema,[])]
    else: raise ValueError(f)
    return dict(family=f,language=language,prompt=prompt,name=name,answer=code,mutant=bad,cases=cases)

def check_trusted(row,code):
    import copy
    if row["language"]=="python":
        ns={}
        exec(compile(code,"<trusted-reference>","exec"),ns)
        fun=ns[row["name"]]
        for args,expected in row["cases"]:
            vals=copy.deepcopy(args)
            if fun(*vals)!=expected or vals!=args: return False
    else:
        for schema,expected in row["cases"]:
            with sqlite3.connect(":memory:") as db:
                db.executescript(schema)
                if [list(v) for v in db.execute(code)]!=expected: return False
    return True

def generate():
    rng=random.Random(1410); rows=[]; seen=set()
    for split,forms,n,start in (("train",TRAIN,50,100),("validation",TRAIN,10,1000),("holdout",HOLDOUT,20,2000)):
        for f in forms:
            for k in range(start,start+n):
                row=make(f,k,rng)
                if not check_trusted(row,row["answer"]) or check_trusted(row,row["mutant"]):
                    raise ValueError("reference failed or faulty implementation survived")
                key=hashlib.sha256(row["prompt"].encode()).hexdigest()
                if key in seen: raise ValueError("duplicate")
                seen.add(key); row.update(split=split,id=key); rows.append(row)
    rng.shuffle(rows)
    assert len(rows)==400 and not set(TRAIN)&set(HOLDOUT)
    return rows

def main():
    p=argparse.ArgumentParser(); p.add_argument("out",type=Path); args=p.parse_args()
    rows=generate(); args.out.mkdir(parents=True,exist_ok=False); manifest={}
    for split in ("train","validation","holdout"):
        group=[r for r in rows if r["split"]==split]
        data="".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in group).encode()
        (args.out/(split+".jsonl")).write_bytes(data)
        manifest[split]={"count":len(group),"sha256":hashlib.sha256(data).hexdigest()}
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))
if __name__=="__main__": main()
