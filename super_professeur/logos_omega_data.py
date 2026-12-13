"""OMEGA DATA: diverse exact curricula, semantic problem keys and leak checks.

Development/audit rows are consulted ONLY for exclusion, never for solutions
or adaptive weights here. This is not a full pretraining contamination audit.
"""
import random
from fractions import Fraction as F
from .logos_omega_foundation import suite,DOMAINS,LANGS,digest
from .logos_omega_teacher import corpus as large_corpus
from .logos_omega_knowledge import learning_path

PER_LEVEL=100
LEVELS=(1,2,3)
UNITS={"kinetic_energy":" J","rectangle_area":" m²","ohm_law":" V"}
SOURCE="omega-diverse-teacher-v1"

def problem_key(domain,parameters,*,equation="plus"):
    p=[F(x) for x in parameters]
    if domain=="linear_equation":
        a,b,c=p
        p=[a,c-b if equation=="plus" else c+b]
    elif domain in ("mean","fraction_addition","rectangle_area"):
        p=sorted(p)
    return digest([domain,[str(x) for x in p]])

def protected_keys():
    return {problem_key(r["domain"],r["parameters"],equation="minus")
            for rows in suite().values() for r in rows}

def draw(domain,level,rng):
    limit=(12,40,99)[level-1]
    a,b,c,d=[rng.randint(2,limit) for _ in range(4)]
    if domain=="linear_equation":
        x=F(b if level==1 else -b,c if level==3 else 1)
        if level==3 and x.denominator==1:
            return None
        return [a,c,a*x+c]
    if domain=="mean":
        return sorted([a,b,c]+([d] if level>=2 else [])+([rng.randint(-limit,limit)] if level==3 else []))
    if domain=="fraction_addition":
        return sorted([F(a,b),F(-c if level==3 else c,b if level==1 else d)])
    if domain=="kinetic_energy":
        return [a,F(b,1 if level==1 else c)]
    if domain=="rectangle_area":
        return sorted([F(a),F(b,1 if level==1 else c)])
    return [a,F(b,1 if level==1 else c)]

def worked(domain,p,lang):
    p=[F(x) for x in p];fr=lang=="fr"
    if domain=="linear_equation":
        a,b,c=p;v=(c-b)/a
        q=f"{'Résous' if fr else 'Solve'} {a}x + {b} = {c}."
        steps=[f"{a}x = {c} - {b} = {c-b}",f"x = ({c-b})/{a} = {v}"]
    elif domain=="mean":
        nums=", ".join(map(str,p));v=sum(p)/len(p)
        q=f"{'Calcule la moyenne de' if fr else 'Find the mean of'} {nums}."
        steps=[f"S = {' + '.join(map(str,p))} = {sum(p)}",f"M = S/{len(p)} = {v}"]
    elif domain=="fraction_addition":
        a,b=p;v=a+b
        q=f"{'Additionne' if fr else 'Add'} ({a}) + ({b})."
        steps=[f"({a}) + ({b}) = ({a.numerator} × {b.denominator} + {b.numerator} × {a.denominator})/({a.denominator} × {b.denominator})",f"= {v}"]
    elif domain=="kinetic_energy":
        m,s=p;v=m*s*s/2
        q=f"Calcule E pour m={m} kg et v={s} m/s en mécanique classique." if fr else f"Find kinetic energy for m={m} kg and v={s} m/s in classical mechanics."
        steps=[f"v² = {s*s}",f"E = {m} × {s*s}/2 = {v} J"]
    elif domain=="rectangle_area":
        a,b=p;v=a*b
        q=f"Calcule l'aire d'un rectangle {a} m × {b} m." if fr else f"Find the area of a {a} m × {b} m rectangle."
        steps=[f"A = {a} × {b} = {v} m²"]
    else:
        a,b=p;v=a*b
        q=f"Conducteur ohmique : R={a} Ω, I={b} A. Calcule U." if fr else f"Ohmic conductor: R={a} Ω, I={b} A. Find voltage."
        steps=[f"U = {a} × {b} = {v} V"]
    return q,steps,str(v)+UNITS.get(domain,"")

def diverse_corpus():
    excluded=protected_keys()
    seen=set(excluded)
    rng=random.Random(2026121302)
    for domain in DOMAINS:
        for level in LEVELS:
            count=attempts=0
            while count<PER_LEVEL:
                attempts+=1
                if attempts>30000:
                    raise RuntimeError("Insufficient unique training problems")
                p=draw(domain,level,rng)
                if p is None:
                    continue
                key=problem_key(domain,p)
                if key in seen:
                    continue
                seen.add(key);count+=1
                for lang in LANGS:
                    q,steps,answer=worked(domain,p,lang)
                    suffix=" Montre les étapes puis écris Réponse : valeur." if lang=="fr" else " Show the steps then write Answer: value."
                    r={"topic":domain,"language":lang,"level":level,"split":"train",
                       "problem_id":key,"parameters":[str(x) for x in p],
                       "prompt":q+suffix,"chosen":"\n".join(steps)+("\nRéponse : " if lang=="fr" else "\nAnswer: ")+answer,
                       "expected":answer,"steps":steps,"prerequisites":learning_path(domain)[:-1],
                       "source":SOURCE,"training_eligible":True}
                    r["id"]=digest(r)
                    yield r

def recompute(row):
    d=row["topic"];p=list(map(F,row["parameters"]))
    if d=="linear_equation":
        answer=(p[2]-p[1])/p[0]
    elif d=="mean":
        answer=sum(p)/len(p)
    elif d=="fraction_addition":
        answer=sum(p)
    elif d=="kinetic_energy":
        answer=p[0]*p[1]**2/2
    else:
        answer=p[0]*p[1]
    return str(answer)+UNITS.get(d,"")

def dataset():
    """Deterministic, bilingual-pair deduplication across both training sources."""
    excluded=protected_keys()
    seen=set()
    # Dedupe by mathematical problem, language, not surface prompt or source.
    for stream in (diverse_corpus(),large_corpus()):
        for row in stream:
            key=problem_key(row["topic"],row["parameters"])
            identity=(key,row["language"])
            if key in excluded or identity in seen:
                continue
            if row["split"]!="train" or row["expected"]!=recompute(row):
                raise RuntimeError("Invalid training row")
            seen.add(identity)
            yield {**row,"canonical_problem_id":key}

def audit():
    rows=list(dataset())
    cells={};sources={};groups={}
    for r in rows:
        k=f'{r["topic"]}:{r["level"]}:{r["language"]}'
        cells[k]=cells.get(k,0)+1
        sources[r["source"]]=sources.get(r["source"],0)+1
        groups.setdefault(r["canonical_problem_id"],set()).add(r["language"])
    if len(cells)!=36 or any(v!=set(LANGS) for v in groups.values()):
        raise RuntimeError("Unbalanced bilingual dataset")
    return {"examples":len(rows),"unique_problems":len(groups),"by_cell":cells,"by_source":sources,
            "protected_problem_overlap":0,"dataset_sha256":digest(rows),
            "external_validation":False,"training_performed":False}
