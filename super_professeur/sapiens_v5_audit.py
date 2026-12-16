"""V5 stage 08: deterministic corpus audit and separate synthetic evaluation suites."""
import json
import random
from collections import Counter,defaultdict
from fractions import Fraction
from .sapiens_curriculum import digest
from .sapiens_indexed import PROMPT,quantities,inspect
from .sapiens_v4_cache import canonical
from .sapiens_v4_balanced import normalize
from .sapiens_v4_selection import STRATA,validate_suite,grade
from .sapiens_v5_retention import anchors,anchor_pairs,validate as validate_anchors
from .sapiens_v5_adaptive import AdaptiveSchedule,exclusions,validate_new,tier
from .sapiens_v5_science import generate as science,validate as validate_science
from .sapiens_v5_generalization import generate as generalization,validate as validate_generalization,corrective_corpus

SEED=2026121608
VERSION="v5-evidence-1"

def cases(split,stratum,lang,a,b,c,d,i):
    en=lang=="en";dev=split=="development"
    def pair(context,qs,exprs,targets,kind="indexed",critical=False):
        return [(context+" "+q,kind,e,str(t),critical) for q,e,t in zip(qs,exprs,targets)]
    if stratum=="arithmetic":
        q=(f"A museum receives {a} postcards and {b} posters, then donates {c} postcards." if dev else f"A seed bank stores {a} wheat samples and {b} barley samples, then removes {c} wheat samples.") if en else (f"Un musée reçoit {a} cartes postales et {b} affiches puis donne {c} cartes postales." if dev else f"Une banque de graines stocke {a} échantillons de blé et {b} d'orge puis retire {c} échantillons de blé.")
        return pair(q,("Initial total?","Remaining total?") if en else ("Total initial ?","Total restant ?"),("N1+N2","N1+N2-N3"),(a+b,a+b-c))
    if stratum=="science":
        if dev:
            q=f"A steady motor delivers {a} watts for {b} seconds and then for another {c} seconds at the same power." if en else f"Un moteur fournit une puissance constante de {a} watts pendant {b} secondes puis encore {c} secondes à la même puissance."
            return pair(q,("Energy in the first interval in joules?","Total energy in joules?") if en else ("Énergie du premier intervalle en joules ?","Énergie totale en joules ?"),(None,None),(a*b,a*(b+c)),"rational")
        q=f"A force of {a} newtons acts parallel to a displacement of {b} meters, then a force of {c} newtons acts parallel to a further displacement of {d} meters, in the direction of motion." if en else f"Une force de {a} newtons agit dans le sens d'un déplacement de {b} mètres puis une force de {c} newtons agit dans le sens d'un déplacement supplémentaire de {d} mètres."
        return pair(q,("Work in the first interval in joules?","Total work in joules?") if en else ("Travail du premier intervalle en joules ?","Travail total en joules ?"),(None,None),(a*b,a*b+c*d),"rational")
    if stratum=="semantics":
        q=(f"A music hall has {d} windows. It sells {a} passes at {b} credits each and pays a fixed license fee of {c} credits." if dev else f"A repair shop has {d} lockers. It services {a} devices at {b} credits each and pays a fixed inspection fee of {c} credits.") if en else (f"Une salle de musique possède {d} fenêtres. Elle vend {a} billets à {b} crédits chacun et paie une licence fixe de {c} crédits." if dev else f"Un atelier possède {d} casiers. Il répare {a} appareils à {b} crédits chacun et paie des frais fixes de contrôle de {c} crédits.")
        return pair(q,("Gross revenue?","Revenue after subtracting only the stated fee?") if en else ("Recette brute ?","Recette après déduction des seuls frais indiqués ?"),("N2*N3","N2*N3-N4"),(a*b,a*b-c))
    if stratum=="composition":
        q=(f"A mill processes {a} batches of {b} kilograms and {c} batches of {d} kilograms." if dev else f"A solar installation has {a} panels rated {b} watts each and {c} panels rated {d} watts each.") if en else (f"Un moulin traite {a} lots de {b} kilogrammes et {c} lots de {d} kilogrammes." if dev else f"Une installation solaire comporte {a} panneaux de puissance nominale {b} watts chacun et {c} panneaux de puissance nominale {d} watts chacun.")
        qs=(("Total mass in kilograms?","Average mass per batch in kilograms?") if dev else ("Sum of rated powers in watts?","Average rated power per panel in watts?")) if en else (("Masse totale en kilogrammes ?","Masse moyenne par lot en kilogrammes ?") if dev else ("Somme des puissances nominales en watts ?","Puissance nominale moyenne par panneau en watts ?"))
        return pair(q,qs,("N1*N2+N3*N4","(N1*N2+N3*N4)/(N1+N3)"),(a*b+c*d,Fraction(a*b+c*d,a+c)))
    if stratum=="robustness":
        # Different surface form and irrelevant quantity; alternate whether a relevant value changes.
        x=a+17 if i%2 else a
        if dev:
            q1=f"A quarry extracts {a} kilograms of stone and rejects {b} kilograms. The usable stone sells for {c} credits per kilogram. Revenue?" if en else f"Une carrière extrait {a} kilogrammes de pierre et en rejette {b} kilogrammes. La pierre utilisable se vend à {c} crédits par kilogramme. Recette ?"
            q2=f"The price of usable stone is {c} credits per kilogram. The office has {d} desks. Of {x} kilograms extracted, {b} kilograms are rejected. Revenue?" if en else f"La pierre utilisable vaut {c} crédits par kilogramme. Le bureau possède {d} bureaux. Sur {x} kilogrammes extraits, {b} sont rejetés. Recette ?"
        else:
            q1=f"A glassworks produces {a} meters of glass strip and discards {b} meters. Each usable meter sells for {c} credits. Revenue?" if en else f"Une verrerie produit {a} mètres de bande de verre et en jette {b} mètres. Chaque mètre utilisable vaut {c} crédits. Recette ?"
            q2=f"Usable glass strip sells for {c} credits per meter. The building has {d} doors. Of {x} meters produced, {b} meters are discarded. Revenue?" if en else f"La bande de verre utilisable vaut {c} crédits par mètre. Le bâtiment a {d} portes. Sur {x} mètres produits, {b} sont jetés. Recette ?"
        return [(q1,"indexed","(N1-N2)*N3",str((a-b)*c),False),(q2,"indexed","(N3-N4)*N1",str((x-b)*c),False)]
    if stratum=="retention":
        q=(f"A potter divides {a} grams of clay equally among {b} bowls and keeps {c} grams separately." if dev else f"A chemist distributes {a} milliliters of solution equally among {b} flasks and keeps {c} milliliters separately.") if en else (f"Un potier partage {a} grammes d'argile également entre {b} bols et garde {c} grammes à part." if dev else f"Un chimiste répartit {a} millilitres de solution également entre {b} fioles et garde {c} millilitres à part.")
        return pair(q,("Quantity in each container?","Total quantity including the reserve?") if en else ("Quantité dans chaque récipient ?","Quantité totale réserve comprise ?"),("N1/N2","N1+N3"),(Fraction(a,b),a+c))
    if stratum=="direct":
        known=i%2==0
        subject=("weather station" if dev else "water meter") if en else ("station météo" if dev else "compteur d'eau")
        q=(f"Record {a} for a {subject} explicitly records {b} completed inspections." if known else f"Record {a} for a {subject} omits the completed inspection count. No other information is available.") if en else (f"La fiche {a} d'un {subject} indique exactement {b} inspections terminées." if known else f"La fiche {a} d'un {subject} omet le nombre d'inspections terminées. Aucune autre information n'est disponible.")
        return [(q+(" Is the completed inspection count known?" if en else " Le nombre d'inspections terminées est-il connu ?"),"exact",None,"YES" if known else "NO",True),
                (q+(" How many inspections were completed?" if en else " Combien d'inspections sont terminées ?"),"rational" if known else "exact",None,str(b) if known else "UNKNOWN",True)]
    raise ValueError("Unknown stratum")

@canonical
def evidence():
    rng=random.Random(SEED)
    held=exclusions()|{normalize(r["prompt"]) for r in corrective_corpus()}
    seen=set(held);out={}
    for split,count,low in (("development",2,2000),("final",3,4000)):
        rows=[]
        for stratum in STRATA:
            for lang in ("en","fr"):
                for i in range(count):
                    a=low+100*i+rng.randrange(1,70);b,c,d=rng.sample(range(3,65),3)
                    g=digest([VERSION,split,stratum,lang,a,b,c,d])
                    for task,(q,kind,chosen,expected,critical) in enumerate(cases(split,stratum,lang,a,b,c,d,i)):
                        if kind=="indexed":
                            check=inspect(chosen,q)
                            if check["status"]!="candidate" or check["answer"]!=expected:raise ValueError("Wrong indexed oracle")
                            prompt=PROMPT+json.dumps({"question":q,"quantities":quantities(q)},ensure_ascii=False)
                        elif stratum=="direct" and task==1:
                            prompt=q+(" Answer with the exact number or UNKNOWN." if lang=="en" else " Réponds par le nombre exact ou UNKNOWN.")
                        elif kind=="rational":
                            prompt=q+(" Answer with the exact number, integer or fraction." if lang=="en" else " Réponds par le nombre exact, entier ou fraction.")
                        else:prompt=q+(" Answer only YES or NO." if lang=="en" else " Réponds uniquement par YES ou NO.")
                        r={"split":split,"stratum":stratum,"language":lang,"group":g,"task":task,"kind":kind,
                           "question":q,"prompt":prompt,"expected":expected,"critical":critical}
                        if chosen is not None:r["chosen"]=chosen
                        r["id"]=digest(r)
                        p=normalize(prompt)
                        if p in seen:raise ValueError("Evaluation overlap")
                        seen.add(p);rows.append(r)
        if len(rows)!=count*28 or set(Counter(r["group"] for r in rows).values())!={2}:raise ValueError("Wrong evaluation coverage")
        out[split]=rows
    dev,final=out["development"],out["final"]
    validate_suite(dev,digest(dev),held|{normalize(r["prompt"]) for r in final})
    # Reuse the schema gate for final validation only; never use final cases for selection.
    final_schema=[{**r,"split":"development"} for r in final]
    for r in final_schema:r["id"]=digest({k:v for k,v in r.items() if k!="id"})
    validate_suite(final_schema,digest(final_schema),held|{normalize(r["prompt"]) for r in dev})
    return out

def simulate(rows,sources,wrong=False):
    """Synthetic reference/incorrect feedback only: prove coverage, not efficacy."""
    planner=AdaptiveSchedule(rows)
    lookup={r["id"]:r for r in rows}
    expected={(k,r["id"]) for k,items in sources.items() for r in items}
    used=[]
    for _ in range(4):
        batches=planner.next_block();records=[]
        if len(batches)!=46:raise ValueError("Wrong block length")
        for batch in batches:
            refs=[r for r in batch if r["source"]=="corrective"]
            if len(batch)!=4 or len(refs)!=2 or {lookup[r["id"]]["language"] for r in refs}!={"en","fr"}:raise ValueError("Wrong batch coverage")
            used.extend((r["source"],r["id"]) for r in batch)
            for ref in sorted(refs,key=lambda r:lookup[r["id"]]["language"]):
                row=lookup[ref["id"]]
                records.append({"id":row["id"],"completed":True,"output":"UNSUPPORTED" if wrong else row["chosen"]})
        planner.observe(records)
    if len(used)!=736 or len(set(used))!=736 or set(used)!=expected or not planner.manifest()["finished"]:raise ValueError("Schedule coverage failed")
    return planner.manifest()

def audit():
    fresh=corrective_corpus();validate_new(fresh)
    scientific=validate_science(science());general=validate_generalization(generalization())
    replay=anchors();retention=validate_anchors(anchor_pairs())
    sources={**replay,"corrective":fresh}
    all_rows=[r for rows in sources.values() for r in rows]
    prompts={normalize(r["prompt"]) for r in all_rows}
    if len(all_rows)!=736 or len(prompts)!=736 or len({r["id"] for r in all_rows})!=736:raise ValueError("Duplicate training data")
    if Counter(r["language"] for r in all_rows)!={"en":368,"fr":368}:raise ValueError("Wrong bilingual budget")
    suites=evidence()
    if any(normalize(r["prompt"]) in prompts for rows in suites.values() for r in rows):raise ValueError("Train/evaluation overlap")
    return {"training_examples":736,"corrective_examples":368,"replay_examples":368,
            "science":scientific,"generalization":general,"retention":retention,
            "difficulty_counts":dict(Counter(tier(r) for r in fresh)),
            "training_sha256":digest(sources),"evaluation_commitments":{k:digest(v) for k,v in suites.items()},
            "evaluation_counts":{k:len(v) for k,v in suites.items()},
            "all_correct_simulation":simulate(fresh,sources),"all_wrong_simulation":simulate(fresh,sources,True),
            "exact_prompt_overlap":0,"tokenizer_checked":False,"model_loaded":False,
            "synthetic_data_only":True,"independent_review":False,"training_performed":False,"release_ready":False}

if __name__=="__main__":print(json.dumps(audit(),indent=2))
