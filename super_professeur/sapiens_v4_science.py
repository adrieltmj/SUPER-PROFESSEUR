"""V4 synthetic scientific calculation corpus; explicit assumptions and units."""
import random
from collections import Counter, defaultdict
from fractions import Fraction
from .sapiens_curriculum import digest, generate as v1
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_curriculum_v3 import generate as v3
from .sapiens_v3_evaluation import suites
from .sapiens_multidisciplinary import generate as direct_eval
from .sapiens_multidisciplinary_training import direct_rows
from .sapiens_v4_balanced import generate as balanced, normalize
from .sapiens_independent import number

VERSION = "v4-science"
SEED = 2026121512
FAMILIES = ("mechanics", "electricity", "thermal", "waves", "hydrostatics", "energy")
UNITS = {
    "mechanics": ("m/s", "m", "m/s"),
    "electricity": ("ohm", "V", "W"),
    "thermal": ("J/K", "J", "W"),
    "waves": ("Hz", "s", "m/s"),
    "hydrostatics": ("Pa", "N", "kg"),
    "energy": ("J", "J", "J"),
}

def oracle(family, values):
    if family not in FAMILIES or len(values) != 4 or any(type(v) is not int or v <= 0 for v in values):
        raise ValueError("Invalid scientific parameters")
    a,b,c,d = map(Fraction, values)
    if family == "mechanics": # from rest, uniform acceleration
        return a*b, a*b*b/2, a*b/2
    if family == "electricity": # two ideal series resistors
        return a+b, c*(a+b), c*c*(a+b)
    if family == "thermal": # isolated heating, constant specific heat
        return a*b, a*b*c, a*b*c/d
    if family == "waves": # periodic waves, constant propagation speed
        return a/b, b/a, c*a/b
    if family == "hydrostatics": # gauge pressure and horizontal plate, g=10
        return 10*a*b, 10*a*b*c, a*b*c
    if d >= 100: raise ValueError("Efficiency must be below 100 percent")
    total = a*b
    return total, total*d/100, total*(100-d)/100

def describe(family, values, lang, supplied):
    a,b,c,d = values
    en = lang == "en"
    if family == "mechanics":
        context = f"A cart starts from rest and travels in a straight line with constant acceleration {a} m/s squared for {b} seconds." if en else f"Un chariot part du repos et se déplace en ligne droite avec une accélération constante de {a} m/s² pendant {b} secondes."
        law = "Use v = acceleration times time and displacement = acceleration times time squared divided by two." if en else "Utilise v = accélération fois durée et déplacement = accélération fois durée au carré divisée par deux."
        q = ("Final speed in m/s?", "Distance traveled in meters?", "Average speed in m/s?") if en else ("Vitesse finale en m/s ?", "Distance parcourue en mètres ?", "Vitesse moyenne en m/s ?")
    elif family == "electricity":
        context = f"Two ideal resistors of {a} and {b} ohms are connected in series and carry a constant current of {c} amperes." if en else f"Deux résistances idéales de {a} et {b} ohms sont montées en série et parcourues par un courant constant de {c} ampères."
        law = "Series resistances add; voltage equals current times total resistance; power equals current times voltage." if en else "Les résistances en série s'additionnent ; la tension vaut courant fois résistance totale ; la puissance vaut courant fois tension."
        q = ("Total resistance in ohms?", "Total voltage in volts?", "Total dissipated power in watts?") if en else ("Résistance totale en ohms ?", "Tension totale en volts ?", "Puissance totale dissipée en watts ?")
    elif family == "thermal":
        context = f"A solid sample of mass {a} kg and constant specific heat {b} J/(kg K) warms by {c} K in {d} seconds. Assume no heat loss or phase change." if en else f"Un solide de masse {a} kg et de capacité thermique massique constante {b} J/(kg K) s'échauffe de {c} K en {d} secondes. Aucune perte thermique ni changement de phase."
        law = "Heat capacity equals mass times specific heat; energy equals heat capacity times temperature change." if en else "La capacité thermique vaut masse fois capacité thermique massique ; l'énergie vaut capacité thermique fois variation de température."
        q = ("Sample heat capacity in J/K?", "Energy absorbed in joules?", "Average heating power in watts?") if en else ("Capacité thermique du solide en J/K ?", "Énergie absorbée en joules ?", "Puissance moyenne de chauffage en watts ?")
    elif family == "waves":
        context = f"A periodic traveling wave completes {a} cycles in {b} seconds and has wavelength {c} meters." if en else f"Une onde progressive périodique effectue {a} cycles en {b} secondes et sa longueur d'onde vaut {c} mètres."
        law = "Frequency is cycles divided by duration; period is the reciprocal of frequency; wave speed is wavelength times frequency." if en else "La fréquence vaut nombre de cycles divisé par durée ; la période est l'inverse de la fréquence ; la célérité vaut longueur d'onde fois fréquence."
        q = ("Frequency in hertz?", "Period in seconds?", "Wave speed in m/s?") if en else ("Fréquence en hertz ?", "Période en secondes ?", "Célérité en m/s ?")
    elif family == "hydrostatics":
        context = f"A static uniform fluid of density {a} kg/m³ lies above a horizontal plate at depth {b} meters, area {c} m². Use gravitational acceleration 10 m/s squared and gauge pressure relative to the surface." if en else f"Un fluide homogène au repos de masse volumique {a} kg/m³ surmonte une plaque horizontale à {b} mètres de profondeur, d'aire {c} m². Prends une pesanteur de 10 m/s² et la pression relative à la surface."
        law = "Gauge pressure equals density times gravity times depth; its force on the plate is pressure times area." if en else "La pression relative vaut masse volumique fois pesanteur fois profondeur ; sa force sur la plaque vaut pression fois aire."
        q = ("Gauge pressure at the plate in pascals?", "Force due to gauge pressure on the plate in newtons?", "Mass of the vertical fluid column above the plate in kg?") if en else ("Pression relative au niveau de la plaque en pascals ?", "Force due à la pression relative sur la plaque en newtons ?", "Masse de la colonne verticale de fluide au-dessus de la plaque en kg ?")
    elif family == "energy":
        context = f"A steady device draws {a} watts for {b} seconds. It converts exactly {d}% of its input energy into useful output; the remainder is waste energy." if en else f"Un appareil en régime constant absorbe {a} watts pendant {b} secondes. Il convertit exactement {d}% de l'énergie absorbée en énergie utile ; le reste est perdu."
        law = "Input energy equals power times time; useful energy equals input energy times efficiency as a fraction." if en else "L'énergie absorbée vaut puissance fois durée ; l'énergie utile vaut énergie absorbée fois rendement exprimé en fraction."
        q = ("Input energy in joules?", "Useful energy in joules?", "Waste energy in joules?") if en else ("Énergie absorbée en joules ?", "Énergie utile en joules ?", "Énergie perdue en joules ?")
    else: raise ValueError("Unknown family")
    return context + (" " + law if supplied else ""), q

def generate():
    held = {normalize(r["prompt"]) for source in (v1(),v2(),v3(),suites()) for group in source.values() for r in group}
    held.update(normalize(r["prompt"]) for r in direct_eval()[0])
    held.update(normalize(r["prompt"]) for r in direct_rows()+balanced())
    rng = random.Random(SEED)
    rows = []
    for family in FAMILIES:
        for lang in ("en","fr"):
            for i in range(6):
                # Unique first parameter within each domain/language and bounded arithmetic.
                a = (800 + 10*i + rng.randrange(10)) if family == "hydrostatics" else 5 + 4*i + rng.randrange(4)
                b = rng.randint(200,450) if family == "thermal" else rng.randint(2,12)
                c = rng.randint(2,9)
                d = rng.randint(20,80) if family == "energy" else rng.randint(2,12)
                values = (a,b,c,d)
                supplied = i % 2 == 0
                context, questions = describe(family,values,lang,supplied)
                group = digest([VERSION,family,lang,context])
                targets = oracle(family,values)
                for task,(q,target,unit) in enumerate(zip(questions,targets,UNITS[family])):
                    text = context+" "+q
                    suffix = " Answer only the exact number (an integer or fraction), without units." if lang=="en" else " Réponds uniquement par le nombre exact (entier ou fraction), sans unité."
                    row = {"split":"train","origin":VERSION,"family":family,"language":lang,"group":group,
                           "task":task,"question":text,"prompt":text+suffix,"chosen":str(target),
                           "answer_kind":"rational","unit":unit,"formula_supplied":supplied,"parameters":list(values)}
                    if number(row["chosen"]) != target:raise ValueError("Invalid scientific target")
                    row["id"]=digest(row)
                    rows.append(row)
    if len(rows)!=216 or len({r["id"] for r in rows})!=216 or len({normalize(r["prompt"]) for r in rows})!=216 or any(normalize(r["prompt"]) in held for r in rows):
        raise ValueError("Duplicate or historical prompt overlap")
    random.Random(SEED+1).shuffle(rows)
    return rows

def validate(rows):
    if rows!=generate():raise ValueError("Noncanonical science corpus")
    groups=defaultdict(list)
    coverage=Counter()
    for r in rows:
        groups[r["group"]].append(r)
        coverage[r["family"],r["language"],r["formula_supplied"]]+=1
        if number(r["chosen"])!=oracle(r["family"],r["parameters"])[r["task"]] or r["unit"]!=UNITS[r["family"]][r["task"]]:
            raise ValueError("Invalid scientific key")
    if len(groups)!=72 or any(sorted(r["task"] for r in group)!=[0,1,2] for group in groups.values()) or len(coverage)!=24 or set(coverage.values())!={9}:
        raise ValueError("Unbalanced scientific corpus")
    return {"examples":216,"groups":72,"families":dict(Counter(r["family"] for r in rows)),
            "languages":dict(Counter(r["language"] for r in rows)),
            "formula_supplied":108,"formula_not_supplied":108,"corpus_sha256":digest(rows),
            "exact_historical_prompt_overlap":0,"independent_scientific_review":False,"training_performed":False}

if __name__=="__main__":
    import json
    print(json.dumps(validate(generate()),indent=2))
