"""V5 stage 05: scientific method/answer contrasts, no model calls."""
import json
import random
from collections import Counter,defaultdict
from fractions import Fraction
from .sapiens_curriculum import digest
from .sapiens_independent import number
from .sapiens_indexed import PROMPT,quantities,inspect
from .sapiens_v4_cache import canonical
from .sapiens_v4_balanced import normalize
from .sapiens_v5_adaptive import exclusions,correct,tier

VERSION="v5-science"
SEED=2026121605
CALC=("momentum","electricity","thermal","waves","density","energy")
FAMILIES=CALC+("dimensions","uncertainty")

def oracle(family,values):
    if family not in CALC or len(values)!=3 or any(type(x) is not int or x<=0 for x in values):
        raise ValueError("Invalid physical parameters")
    a,b,c=map(Fraction,values)
    if family=="momentum":
        if c>=b:raise ValueError("Expected speed decrease")
        return a*b,a*(b-c)
    if family=="electricity":return a*b,b*b*a
    if family=="thermal":return a*b,a*b*c
    if family=="waves":return a/b,a*c/b
    if family=="density":return a/b,a*c/b
    if c>=100:raise ValueError("Efficiency out of range")
    return a*b,a*b*c/100

# Each bilingual context gives a grounded expression and a different
# exact numerical answer. Explicit laws are supplied for half the cases.
def describe(family,values,lang,supplied):
    a,b,c=values;en=lang=="en"
    if family=="momentum":
        context=f"A freight sled of mass {a} kg slows from {b} m/s to {c} m/s without reversing direction." if en else f"Un traîneau de fret de masse {a} kg ralentit de {b} m/s à {c} m/s sans changer de sens."
        law=" Momentum equals mass times velocity." if en else " La quantité de mouvement vaut masse fois vitesse."
        qs=("Initial momentum in kg m/s?","Magnitude of momentum lost in kg m/s?") if en else ("Quantité de mouvement initiale en kg m/s ?","Valeur de la quantité de mouvement perdue en kg m/s ?")
        expr="N1*N2";units=("kg m/s","kg m/s")
    elif family=="electricity":
        context=f"An ideal resistive heater has resistance {a} ohms and carries a steady current of {b} amperes." if en else f"Un radiateur résistif idéal présente une résistance de {a} ohms et reçoit un courant constant de {b} ampères."
        law=" Voltage equals resistance times current; power equals voltage times current." if en else " La tension vaut résistance fois courant ; la puissance vaut tension fois courant."
        qs=("Voltage across the heater in volts?","Power dissipated in watts?") if en else ("Tension aux bornes du radiateur en volts ?","Puissance dissipée en watts ?")
        expr="N1*N2";units=("V","W")
    elif family=="thermal":
        context=f"A ceramic block of mass {a} kg has specific heat {b} J/(kg K), constant over a temperature rise of {c} K. Assume no phase change." if en else f"Un bloc de céramique de masse {a} kg a une capacité thermique massique de {b} J/(kg K), constante pour une hausse de température de {c} K. Aucun changement de phase."
        law=" Heat capacity is mass times specific heat; absorbed heat is capacity times temperature rise." if en else " La capacité thermique vaut masse fois capacité massique ; la chaleur absorbée vaut capacité fois hausse de température."
        qs=("Heat capacity in J/K?","Heat absorbed in joules?") if en else ("Capacité thermique en J/K ?","Chaleur absorbée en joules ?")
        expr="N1*N2";units=("J/K","J")
    elif family=="waves":
        context=f"A periodic wave passes a sensor {a} times in {b} seconds. Its wavelength is {c} meters." if en else f"Une onde périodique passe devant un capteur {a} fois en {b} secondes. Sa longueur d'onde vaut {c} mètres."
        law=" Frequency is cycle count divided by time; wave speed is frequency times wavelength." if en else " La fréquence vaut nombre de cycles divisé par durée ; la célérité vaut fréquence fois longueur d'onde."
        qs=("Frequency in hertz?","Propagation speed in m/s?") if en else ("Fréquence en hertz ?","Célérité en m/s ?")
        expr="N1/N2";units=("Hz","m/s")
    elif family=="density":
        context=f"A homogeneous liquid has a sample of mass {a} grams occupying {b} milliliters. A second sample of the same liquid occupies {c} milliliters at the same temperature." if en else f"Un liquide homogène a un échantillon de masse {a} grammes occupant {b} millilitres. Un second échantillon du même liquide occupe {c} millilitres à la même température."
        law=" Density equals mass divided by volume; mass equals density times volume." if en else " La masse volumique vaut masse divisée par volume ; la masse vaut masse volumique fois volume."
        qs=("Density in grams per milliliter?","Mass of the second sample in grams?") if en else ("Masse volumique en grammes par millilitre ?","Masse du second échantillon en grammes ?")
        expr="N1/N2";units=("g/mL","g")
    else:
        context=f"A constant-power pump consumes {a} watts for {b} seconds with an energy efficiency of {c}%." if en else f"Une pompe à puissance constante consomme {a} watts pendant {b} secondes avec un rendement énergétique de {c}%."
        law=" Input energy equals power times time; useful energy equals input energy times efficiency as a fraction." if en else " L'énergie absorbée vaut puissance fois durée ; l'énergie utile vaut énergie absorbée fois rendement exprimé en fraction."
        qs=("Input energy in joules?","Useful energy in joules?") if en else ("Énergie absorbée en joules ?","Énergie utile en joules ?")
        expr="N1*N2";units=("J","J")
    return context+(law if supplied else ""),qs,expr,units

def make_row(family,lang,group,task,question,kind,target,**metadata):
    en=lang=="en"
    if kind=="indexed":
        prompt=PROMPT+json.dumps({"question":question,"quantities":quantities(question)},ensure_ascii=False)
    elif metadata.get("number_or_unknown"):
        prompt=question+(" Return the exact number or UNKNOWN if it cannot be determined." if en else " Renvoie le nombre exact ou UNKNOWN s'il est impossible à déterminer.")
    elif kind=="rational":
        prompt=question+(" Return only the exact number, as an integer or fraction, without units." if en else " Renvoie uniquement le nombre exact, entier ou fraction, sans unité.")
    else:
        prompt=question+(" Answer only YES or NO." if en else " Réponds uniquement par YES ou NO.")
    row={"origin":VERSION,"split":"train","family":family,"language":lang,"group":group,
         "task":task,"question":question,"prompt":prompt,"kind":kind,"chosen":str(target),**metadata}
    row["id"]=digest(row)
    return row

@canonical
def generate():
    rng=random.Random(SEED);rows=[]
    for family in CALC:
        for lang in ("en","fr"):
            for i in range(6):
                # Mix small operands with large products and nonintegral results.
                a=(7+9*i+rng.randrange(8)) if i<3 else (301+31*i+rng.randrange(20))
                b=rng.randint(11,27) if family=="momentum" else rng.randint(3,19)
                c=rng.randint(1,b-1) if family=="momentum" else rng.randint(2,9)
                if family=="thermal":b*=23
                if family=="energy":c=17+11*i
                values=(a,b,c);supplied=i%2==0
                context,qs,expr,units=describe(family,values,lang,supplied)
                group=digest([VERSION,family,lang,context])
                targets=oracle(family,values)
                q=context+" "+qs[0]
                checked=inspect(expr,q)
                if checked["status"]!="candidate" or checked["answer"]!=str(targets[0]):raise ValueError("Scientific expression mismatch")
                rows.append(make_row(family,lang,group,0,q,"indexed",expr,expected=str(targets[0]),unit=units[0],parameters=list(values),formula_supplied=supplied))
                rows.append(make_row(family,lang,group,1,context+" "+qs[1],"rational",targets[1],unit=units[1],parameters=list(values),formula_supplied=supplied))
    dimensions=(("momentum","quantité de mouvement","kg m/s","J"),
                ("electric current","courant électrique","A","V"),
                ("thermal energy","énergie thermique","J","W"),
                ("wave frequency","fréquence d'onde","Hz","m/s"),
                ("mass density","masse volumique","kg/m³","kg"),
                ("power","puissance","W","J"))
    for lang in ("en","fr"):
        en=lang=="en"
        for i,(eng,fr,good,bad) in enumerate(dimensions):
            name=eng if en else fr;proposed=good if i%2==0 else bad
            context=(f"A laboratory report labels {name} with unit {proposed}." if en else f"Un rapport de laboratoire exprime la grandeur {name} dans l'unité {proposed}.")
            qs=("Is this unit dimensionally appropriate?","Is the unit dimensionally incompatible?") if en else ("Cette unité est-elle dimensionnellement appropriée ?","Cette unité est-elle dimensionnellement incompatible ?")
            group=digest([VERSION,"dimensions",lang,context])
            truth=proposed==good
            for task,(question,target) in enumerate(zip(qs,("YES" if truth else "NO","NO" if truth else "YES"))):
                rows.append(make_row("dimensions",lang,group,task,context+" "+question,"exact",target,proposed_unit=proposed,reference_unit=good))
        for i in range(6):
            known=i%2==0;value=607+i*41+rng.randrange(20)
            context=(f"A calibration record for probe {71+i} gives its measurement as {value} pascals." if known else f"A calibration record for probe {71+i} omits its pressure measurement; no other measurements or physical relations are provided.") if en else (f"Une fiche d'étalonnage de la sonde {71+i} indique une mesure de {value} pascals." if known else f"Une fiche d'étalonnage de la sonde {71+i} omet sa mesure de pression ; aucune autre mesure ni relation physique n'est fournie.")
            group=digest([VERSION,"uncertainty",lang,context])
            q1="Can the measured pressure be determined from this record?" if en else "La pression mesurée peut-elle être déterminée à partir de cette fiche ?"
            q2="What is the measured pressure in pascals?" if en else "Quelle est la pression mesurée en pascals ?"
            rows.append(make_row("uncertainty",lang,group,0,context+" "+q1,"exact","YES" if known else "NO",known=known))
            # Both known and unknown targets share exactly the same response instruction.
            rows.append(make_row("uncertainty",lang,group,1,context+" "+q2,"rational" if known else "exact",value if known else "UNKNOWN",known=known,number_or_unknown=True))
    rng.shuffle(rows)
    if len(rows)!=192 or len({r["id"] for r in rows})!=192 or len({normalize(r["prompt"]) for r in rows})!=192 or any(normalize(r["prompt"]) in exclusions() for r in rows):
        raise ValueError("Scientific corpus overlap or count mismatch")
    return rows

def validate(rows):
    if rows!=generate():raise ValueError("Noncanonical science corpus")
    groups=defaultdict(list);coverage=Counter()
    for r in rows:
        groups[r["group"]].append(r);coverage[r["family"],r["language"]]+=1
        if not correct(r,r["chosen"]):raise ValueError("Invalid target")
        tier(r)
        if r["family"] in CALC:
            target=oracle(r["family"],r["parameters"])[r["task"]]
            if r["kind"]=="indexed":
                if inspect(r["chosen"],r["question"])["answer"]!=str(target) or r["expected"]!=str(target):raise ValueError("Wrong indexed target")
            elif number(r["chosen"])!=target:raise ValueError("Wrong numerical target")
    if len(groups)!=96 or len(coverage)!=16 or set(coverage.values())!={12} or any(sorted(r["task"] for r in g)!=[0,1] for g in groups.values()):raise ValueError("Unbalanced groups")
    for group in groups.values():
        a,b=sorted(group,key=lambda r:r["task"])
        if a["family"]=="dimensions" and {a["chosen"],b["chosen"]}!={"YES","NO"}:raise ValueError("Dimension contrast mismatch")
        if a["family"]=="uncertainty" and ((a["chosen"]=="YES")!=(b["chosen"]!="UNKNOWN") or a["known"]!=b["known"]):raise ValueError("Uncertainty contrast mismatch")
    return {"examples":192,"contexts":96,"families":dict(Counter(r["family"] for r in rows)),
            "languages":dict(Counter(r["language"] for r in rows)),"formats":dict(Counter(r["kind"] for r in rows)),
            "unknown_targets":sum(r["chosen"]=="UNKNOWN" for r in rows),
            "corpus_sha256":digest(rows),"exact_historical_prompt_overlap":0,
            "training_performed":False,"independent_scientific_review":False,"release_ready":False}

if __name__=="__main__":print(json.dumps(validate(generate()),indent=2))
