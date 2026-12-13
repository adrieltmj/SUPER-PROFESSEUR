"""OMEGA FOUNDATION: reproducible, bounded, unseen-combination diagnostics.

Public development suite, not a sealed external examination. Never train on
its case IDs or use its audit partition to select lessons or hyperparameters.
"""
from fractions import Fraction
import hashlib
import json
import math
import random
import re
from .logos_intensive import normalize

DOMAINS=("linear_equation","mean","fraction_addition","kinetic_energy","rectangle_area","ohm_law")
LANGS=("fr","en")
PARTITIONS=("development","audit")
SEED=20261213
PER_DOMAIN=200
UNITS={"kinetic_energy":" J","rectangle_area":" m²","ohm_law":" V"}

def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def parameters(domain,rng):
    a,b,c,d=[rng.randint(2,99) for _ in range(4)]
    if domain=="linear_equation":
        x=rng.choice((-1,1))*b
        return [a,c,a*x-c]
    if domain=="mean":
        return sorted([a,b,c,d])
    if domain=="fraction_addition":
        return sorted([str(Fraction(a,b)),str(Fraction(c,d))])
    if domain=="kinetic_energy":
        return [a,str(Fraction(b,2))]
    return sorted([a,b])

def expected(domain,p):
    if domain=="linear_equation":
        a,b,c=p
        return Fraction(c+b,a)
    if domain=="mean":
        return Fraction(sum(p),len(p))
    if domain=="fraction_addition":
        return sum(map(Fraction,p),Fraction(0))
    if domain=="kinetic_energy":
        m,v=p
        return Fraction(m,2)*Fraction(v)**2
    if domain in ("rectangle_area","ohm_law"):
        return Fraction(p[0]*p[1])
    raise ValueError("Unknown domain")

def question(domain,p,lang):
    if domain=="linear_equation":
        a,b,c=p
        pair=(f"Trouve x tel que {a}x - {b} = {c}.",f"Find x such that {a}x - {b} = {c}.")
    elif domain=="mean":
        nums=", ".join(map(str,p))
        pair=(f"Quelle est la moyenne arithmétique de {nums} ?",f"What is the arithmetic mean of {nums}?")
    elif domain=="fraction_addition":
        pair=(f"Donne la somme exacte de {p[0]} et {p[1]}.",f"Give the exact sum of {p[0]} and {p[1]}.")
    elif domain=="kinetic_energy":
        pair=(f"Une masse de {p[0]} kg se déplace à {p[1]} m/s. Calcule son énergie cinétique.",f"A mass of {p[0]} kg moves at {p[1]} m/s. Calculate its kinetic energy.")
    elif domain=="rectangle_area":
        pair=(f"Un rectangle mesure {p[0]} m par {p[1]} m. Calcule son aire.",f"A rectangle measures {p[0]} m by {p[1]} m. Calculate its area.")
    else:
        pair=(f"Une résistance de {p[0]} ohms est traversée par {p[1]} A. Calcule la tension.",f"A {p[0]} ohm resistor carries {p[1]} A. Calculate the voltage.")
    return pair[lang=="en"]+(" Réponds uniquement par la valeur exacte avec son unité si nécessaire." if lang=="fr" else " Reply only with the exact value and its unit if required.")

def suite():
    rng=random.Random(SEED)
    result={s:[] for s in PARTITIONS}
    for domain in DOMAINS:
        seen=set()
        for split in PARTITIONS:
            # 200 distinct parameter combinations per domain per partition.
            for i in range(PER_DOMAIN):
                for _ in range(1000):
                    p=parameters(domain,rng)
                    identity=digest([domain,p])
                    if identity not in seen:
                        seen.add(identity)
                        break
                else:
                    raise RuntimeError("Unique case budget exhausted")
                lang=LANGS[i%2]
                row={"id":identity,"domain":domain,"parameters":p,"language":lang,"split":split,
                     "prompt":question(domain,p,lang),"expected":str(expected(domain,p))+UNITS.get(domain,""),
                     "training_eligible":False}
                result[split].append(row)
    return result

def parse(raw,domain):
    if type(raw) is not str or len(raw)>4096:
        return None
    try:
        text=normalize(raw)
    except (TypeError,ValueError,AttributeError):
        return None
    if not isinstance(text,str):
        return None
    unit=UNITS.get(domain,"")
    if unit:
        if not text.endswith(unit):
            return None
        text=text[:-len(unit)].strip()
    if not re.fullmatch(r"[+-]?[0-9]{1,32}(?:/[0-9]{1,32}|\.[0-9]{1,32})?",text):
        return None
    try:
        return Fraction(text)
    except (ValueError,ZeroDivisionError):
        return None

def wilson(k,n):
    if not n:
        raise ValueError("Empty evaluation")
    z=1.959963984540054
    p=k/n
    scale=1+z*z/n
    center=(p+z*z/(2*n))/scale
    delta=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/scale
    return [max(0,center-delta),min(1,center+delta)]

def evaluate(split,predictions,*,mode):
    if split not in PARTITIONS or mode not in ("neural_only","tool_assisted","symbolic_reference"):
        raise ValueError("Unknown evaluation protocol")
    rows=suite()[split]
    if type(predictions) is not dict or not set(predictions)<={r["id"] for r in rows}:
        raise ValueError("Unknown case IDs")
    def group(items):
        correct=valid=answered=0
        for r in items:
            raw=predictions.get(r["id"])
            answered+=isinstance(raw,str) and bool(raw.strip())
            value=parse(raw,r["domain"])
            valid+=value is not None
            correct+=value is not None and value==expected(r["domain"],r["parameters"])
        n=len(items)
        return {"total":n,"correct":correct,"answered":answered,"format_valid":valid,
                "accuracy":correct/n,"wilson_95":wilson(correct,n)}
    domains={d:group([r for r in rows if r["domain"]==d]) for d in DOMAINS}
    languages={l:group([r for r in rows if r["language"]==l]) for l in LANGS}
    cells={d+":"+l:group([r for r in rows if r["domain"]==d and r["language"]==l]) for d in DOMAINS for l in LANGS}
    return {"split":split,"mode":mode,"suite_sha256":digest(rows),"overall":group(rows),
            "domains":domains,"languages":languages,"cells":cells,
            "worst_cell":min(v["accuracy"] for v in cells.values()),
            "meets_80_point_target":all(v["accuracy"]>=.8 for v in cells.values()),
            "meets_90_point_target":all(v["accuracy"]>=.9 for v in cells.values()),
            "meets_80_lower_bound":all(v["wilson_95"][0]>=.8 for v in cells.values()),
            "external_validation":False,"automatic_promotion":False}

def paired(split,before,after,*,mode):
    a=evaluate(split,before,mode=mode)
    b=evaluate(split,after,mode=mode)
    rows=suite()[split]
    lost=[];gained=[]
    for r in rows:
        target=expected(r["domain"],r["parameters"])
        x=parse(before.get(r["id"]),r["domain"])==target
        y=parse(after.get(r["id"]),r["domain"])==target
        if x and not y: lost.append(r["id"])
        if y and not x: gained.append(r["id"])
    return {"before":a,"after":b,"lost_ids":lost,"gained_ids":gained,
            "retention":(a["overall"]["correct"]-len(lost))/a["overall"]["correct"] if a["overall"]["correct"] else None,
            "automatic_promotion":False}

if __name__=="__main__":
    print(json.dumps({s:{"cases":len(r),"sha256":digest(r)} for s,r in suite().items()},indent=2))
