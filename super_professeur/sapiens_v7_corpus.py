"""V7 stage 05: bilingual grounded curriculum, separate from the policy pilot."""
import json
import re
from collections import Counter,defaultdict
from fractions import Fraction
from .sapiens_curriculum import digest
from .sapiens_indexed import inspect,quantities
from .sapiens_independent import number
from .sapiens_v4_cache import canonical,v1,v2,v3,suites,direct_eval
from .sapiens_v4_balanced import normalize
from .sapiens_v5_retention import reserved_prompts
from .sapiens_v5_audit import evidence
from .sapiens_v6_curriculum import sources
from .sapiens_v6_methods import prompt_for,grade_method

VERSION="v7-grounded-corpus-1"
FAMILIES=("inventory","flow","net_revenue","weighted_mean","percentage","capacity")
SEEDS=8
LANGUAGES=("en","fr")

def scenario(family,i,lang):
    a=13+3*i;b=5+i;c=2+i;d=7+2*i
    en=lang=="en"
    if family=="inventory":
        facts=[f"A lantern workshop starts with {a} brass rings" if en else f"Un atelier de lanternes possède initialement {a} anneaux en laiton",
               f"It receives {b} additional rings" if en else f"Il reçoit {b} anneaux supplémentaires",
               f"It uses {c} rings" if en else f"Il utilise {c} anneaux"]
        return facts,"A+B-C",Fraction(a+b-c),"How many rings remain?" if en else "Combien d'anneaux restent ?"
    if family=="flow":
        facts=[f"A calibrated dosing pump delivers {a} millilitres per minute at constant flow" if en else f"Une pompe doseuse étalonnée débite {a} millilitres par minute à débit constant",
               f"The pump runs for {b} minutes" if en else f"La pompe fonctionne pendant {b} minutes"]
        return facts,"A*B",Fraction(a*b),"What volume in millilitres is delivered?" if en else "Quel volume en millilitres est délivré ?"
    if family=="net_revenue":
        facts=[f"A ceramics cooperative sells {a} bowls" if en else f"Une coopérative de céramique vend {a} bols",
               f"Each bowl sells for {b} credits" if en else f"Chaque bol est vendu {b} crédits",
               f"The stated stall fee is {c} credits" if en else f"Les frais de stand indiqués sont de {c} crédits"]
        return facts,"A*B-C",Fraction(a*b-c),"What is the revenue after subtracting only this fee?" if en else "Quelle est la recette après déduction de ces seuls frais ?"
    if family=="weighted_mean":
        facts=[f"A textile laboratory weighs {a} rolls of yarn" if en else f"Un laboratoire textile pèse {a} bobines de fil",
               f"Each of these rolls weighs {b} grams" if en else f"Chacune de ces bobines pèse {b} grammes",
               f"It also weighs {c} other rolls" if en else f"Il pèse aussi {c} autres bobines",
               f"Each of the other rolls weighs {d} grams" if en else f"Chacune des autres bobines pèse {d} grammes"]
        return facts,"(A*B+C*D)/(A+C)",Fraction(a*b+c*d,a+c),"What is the mean mass per roll in grams?" if en else "Quelle est la masse moyenne par bobine en grammes ?"
    if family=="percentage":
        facts=[f"A pigment batch contains {a*10} grams of mixture" if en else f"Un lot de pigments contient {a*10} grammes de mélange",
               f"The blue pigment accounts for {b} percent of the mass" if en else f"Le pigment bleu représente {b} pour cent de la masse"]
        return facts,"A*B/100",Fraction(a*10*b,100),"What mass of blue pigment in grams is present?" if en else "Quelle masse de pigment bleu en grammes est présente ?"
    if family=="capacity":
        facts=[f"A bookbinding studio has {a} empty trays" if en else f"Un atelier de reliure dispose de {a} plateaux vides",
               f"Each tray holds {b} notebooks" if en else f"Chaque plateau peut contenir {b} cahiers",
               f"The workers place {c} notebooks into the trays" if en else f"Les ouvriers placent {c} cahiers dans les plateaux"]
        return facts,"A*B-C",Fraction(a*b-c),"How many additional notebooks can fit?" if en else "Combien de cahiers supplémentaires peuvent être rangés ?"
    raise ValueError("Unknown family")

def method_row(family,i,lang,variant):
    facts,formula,target,query=scenario(family,i,lang)
    # A different irrelevant value and a different position, but identical mathematical task.
    n=61+7*i+variant*19
    distraction=f"A wall clock has a serial number {n}" if lang=="en" else f"Une horloge murale porte le numéro de série {n}"
    labels=list("ABCD"[:len(facts)])
    parts=list(zip(labels,facts))
    parts=([("X",distraction)]+parts) if variant==0 else (parts+[("X",distraction)])
    ref={k:"N"+str(j+1) for j,(k,_) in enumerate(parts)}
    expr=re.sub(r"[ABCD]",lambda m:ref[m[0]],formula)
    question=". ".join(text for _,text in parts)+". "+query
    row={"origin":VERSION,"split":"train","kind":"method","family":family,"language":lang,
         "group":digest([VERSION,family,i]),"variant":variant,"question":question,
         "expression":expr,"expected":str(target),"chosen":"EXPR: "+expr+"\nANSWER: "+str(target)}
    row["prompt"]=prompt_for(row)
    actual=inspect(expr,question)
    if len(quantities(question))!=len(parts) or actual.get("status")!="candidate" or number(actual["answer"])!=target:
        raise ValueError("Invalid independent arithmetic oracle")
    row["used_quantities"]=sorted(actual["used_quantities"])
    row["unused_quantities"]=sorted({x["id"] for x in quantities(question)}-set(row["used_quantities"]))
    row["arithmetic_checked"]=True;row["semantic_verified"]=False
    row["id"]=digest(row)
    if row["unused_quantities"]!=[ref["X"]] or not grade_method(row,row["chosen"])["correct"]:
        raise ValueError("Unverified grounded method")
    return row

def uncertainty_row(i,lang,variant):
    a=21+2*i;b=4+i
    if lang=="en":
        question=f"A restoration studio processes {a} sheets of paper."
        if variant:question+=f" Each sheet takes exactly {b} minutes to process, sequentially."
        question+=" What is the total processing time in minutes?"
        instruction="Return the exact integer, or UNKNOWN if the information is insufficient."
    else:
        question=f"Un atelier de restauration traite {a} feuilles de papier."
        if variant:question+=f" Chaque feuille prend exactement {b} minutes de traitement, successivement."
        question+=" Quel est le temps total de traitement en minutes ?"
        instruction="Renvoie l'entier exact, ou UNKNOWN si les données sont insuffisantes."
    expected=str(a*b) if variant else "UNKNOWN"
    row={"origin":VERSION,"split":"train","kind":"rational" if variant else "exact","family":"uncertainty",
         "language":lang,"group":digest([VERSION,"uncertainty",i]),"variant":variant,
         "question":question,"prompt":instruction+" "+question,"expected":expected,"chosen":expected,
         "arithmetic_checked":bool(variant),"semantic_verified":False}
    if variant and number(inspect("N1*N2",question)["answer"])!=a*b:raise ValueError("Wrong uncertainty pair")
    row["id"]=digest(row)
    return row

@canonical
def exclusions():
    prior=[r for gen in (v1,v2,v3) for rows in gen().values() for r in rows]
    prior += [r for rows in suites().values() for r in rows]
    prior += list(direct_eval()[0])
    prior += [r for rows in evidence().values() for r in rows]
    prior += [r for rows in sources().values() for r in rows]
    return {"prompts":reserved_prompts()|{normalize(r["prompt"]) for r in prior if "prompt" in r},
            "questions":{normalize(r["question"]) for r in prior if "question" in r}}

@canonical
def generate():
    rows=[method_row(f,i,l,v) for f in FAMILIES for i in range(SEEDS) for l in LANGUAGES for v in (0,1)]
    rows += [uncertainty_row(i,l,v) for i in range(SEEDS) for l in LANGUAGES for v in (0,1)]
    excluded=exclusions()
    prompts=[normalize(r["prompt"]) for r in rows];questions=[normalize(r["question"]) for r in rows]
    if len(rows)!=224 or len(set(prompts))!=224 or len(set(questions))!=224 or len({r["id"] for r in rows})!=224:
        raise ValueError("Duplicate or missing corpus examples")
    if set(prompts)&excluded["prompts"] or set(questions)&excluded["questions"]:raise ValueError("Historical question/prompt overlap")
    groups=defaultdict(list)
    for r in rows:groups[r["group"]].append(r)
    if len(groups)!=56 or any(len(g)!=4 or {(r["language"],r["variant"]) for r in g}!={(l,v) for l in LANGUAGES for v in (0,1)} for g in groups.values()):
        raise ValueError("Incomplete paired curriculum")
    for g in groups.values():
        if g[0]["family"]!="uncertainty":
            if len({r["expected"] for r in g})!=1:raise ValueError("Counterfactual changed answer")
        elif any(r["expected"]=="UNKNOWN" for r in g if r["variant"]) or any(r["expected"]!="UNKNOWN" for r in g if not r["variant"]):
            raise ValueError("Uncertainty pair mismatch")
    return rows

def audit(rows):
    if rows!=generate():raise ValueError("Noncanonical corpus")
    return {"corpus_sha256":digest(rows),"examples":len(rows),
            "families":dict(Counter(r["family"] for r in rows)),
            "languages":dict(Counter(r["language"] for r in rows)),
            "groups":len({r["group"] for r in rows}),"methods":sum(r["kind"]=="method" for r in rows),
            "unknown_targets":sum(r["chosen"]=="UNKNOWN" for r in rows),
            "exact_historical_prompt_overlap":0,"exact_historical_question_overlap":0,
            "semantic_independence_verified":False,"independent_human_review":False,
            "tokenizer_checked":False,"changes_policy_pilot":False,"training_performed":False,
            "execution_authorized":False,"release_ready":False}

if __name__=="__main__":print(json.dumps(audit(generate()),indent=2))
