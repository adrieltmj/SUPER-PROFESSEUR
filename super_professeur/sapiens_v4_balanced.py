"""V4 training-only format contrast: same context, different requested answer."""
import random
from collections import Counter,defaultdict
from .sapiens_curriculum import digest,generate as v1
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_curriculum_v3 import generate as v3
from .sapiens_v3_evaluation import suites
from .sapiens_multidisciplinary import generate as direct_eval
from .sapiens_multidisciplinary_training import direct_rows
from .sapiens_independent import number

SEED=2026121511
FAMILIES=("math","logic","science","uncertainty")
VERSION="v4-balanced-responses"

def normalize(s):return " ".join(s.casefold().split())

def contexts():
    rng=random.Random(SEED)
    for family in FAMILIES:
        for lang in ("en","fr"):
            en=lang=="en"
            for i in range(6):
                a,b=rng.sample(range(301,450),2)
                # Unique serial within each domain/language; never used as an answer.
                serial=100+i
                prefix=f"Record {serial}. " if en else f"Fiche {serial}. "
                if family=="math":
                    total=a+b
                    t=total+(-3 if i%2==0 else 3)
                    context=f"A tray has {a} blue beads and {b} green beads. The comparison limit is {t} beads." if en else f"Un plateau contient {a} perles bleues et {b} perles vertes. Le seuil de comparaison est de {t} perles."
                    questions=("Is the total strictly greater than the limit?","Is the total at most the limit?","How many beads are on the tray?") if en else ("Le total dépasse-t-il strictement le seuil ?","Le total est-il inférieur ou égal au seuil ?","Combien de perles contient le plateau ?")
                    truth=total>t;value=str(total);kind="rational"
                elif family=="logic":
                    n=2*a+i%2
                    context=f"The integer under consideration is {n}." if en else f"L'entier considéré est {n}."
                    questions=("Is this integer even?","Is this integer odd?","What is its remainder on division by two?") if en else ("Cet entier est-il pair ?","Cet entier est-il impair ?","Quel est son reste dans la division par deux ?")
                    truth=n%2==0;value=str(n%2);kind="rational"
                elif family=="science":
                    volume=3+i;density=a;mass=volume*density
                    t=density+(-5 if i%2==0 else 5)
                    context=f"A uniform sample has mass {mass} grams and volume {volume} cubic centimeters. The comparison density is {t} grams per cubic centimeter." if en else f"Un échantillon homogène a une masse de {mass} grammes et un volume de {volume} centimètres cubes. La masse volumique de comparaison est de {t} grammes par centimètre cube."
                    questions=("Is the sample density strictly greater than the comparison density?","Is the sample density at most the comparison density?","What is the sample density in grams per cubic centimeter?") if en else ("La masse volumique de l'échantillon dépasse-t-elle strictement celle de comparaison ?","La masse volumique de l'échantillon est-elle inférieure ou égale à celle de comparaison ?","Quelle est la masse volumique de l'échantillon en grammes par centimètre cube ?")
                    truth=density>t;value=str(density);kind="rational"
                else:
                    known=i%2==0
                    if en:
                        context=f"A log records the first reading as {a}. "+(f"It records the second reading as {b}." if known else "The second reading is blank. No other information is available.")
                        questions=("Does the log specify the second reading?","Is the second reading missing from the log?","What is the second reading?")
                    else:
                        context=f"Un registre indique {a} comme première mesure. "+(f"Il indique {b} comme deuxième mesure." if known else "La deuxième mesure est absente. Aucune autre information n'est disponible.")
                        questions=("Le registre précise-t-il la deuxième mesure ?","La deuxième mesure manque-t-elle au registre ?","Quelle est la deuxième mesure ?")
                    truth=known;value=str(b) if known else "UNKNOWN";kind="number_or_unknown"
                yield family,lang,prefix+context,questions,truth,value,kind

def generate():
    rows=[]
    held={normalize(r["prompt"]) for source in (v1(),v2(),v3(),suites()) for group in source.values() for r in group}
    held.update(normalize(r["prompt"]) for r in direct_eval()[0])
    held.update(normalize(r["prompt"]) for r in direct_rows())
    for family,lang,context,questions,truth,value,kind in contexts():
        group=digest([VERSION,family,lang,context])
        targets=("YES" if truth else "NO","NO" if truth else "YES",value)
        for task,(q,target) in enumerate(zip(questions,targets)):
            answer_kind="exact" if task<2 or target=="UNKNOWN" else "rational"
            if answer_kind=="rational":number(target)
            if task<2:suffix=" Answer only YES or NO." if lang=="en" else " Réponds uniquement par YES ou NO."
            elif kind=="number_or_unknown":suffix=" Answer only the number, or UNKNOWN if missing." if lang=="en" else " Réponds uniquement par le nombre, ou UNKNOWN si la mesure manque."
            else:suffix=" Answer only the number." if lang=="en" else " Réponds uniquement par le nombre."
            question=context+" "+q
            row={"split":"train","origin":VERSION,"family":family,"language":lang,"group":group,
                 "task":task,"question":question,"prompt":question+suffix,"chosen":target,"answer_kind":answer_kind}
            row["id"]=digest(row);rows.append(row)
    if len(rows)!=144 or len({r["id"] for r in rows})!=144 or len({normalize(r["prompt"]) for r in rows})!=144 or any(normalize(r["prompt"]) in held for r in rows):
        raise ValueError("Duplicate or historical prompt overlap")
    # Deterministic shuffle avoids a fixed YES/NO/numeric sequence.
    random.Random(SEED+1).shuffle(rows)
    return rows

def validate(rows):
    if rows!=generate():raise ValueError("Noncanonical V4 format corpus")
    groups=defaultdict(list)
    binary=Counter();formats=Counter();family_language=Counter()
    for row in rows:
        groups[row["group"]].append(row)
        family_language[row["family"],row["language"]]+=1
        if row["task"]<2:
            binary[row["family"],row["language"],row["chosen"]]+=1
            formats[row["chosen"]]+=1
        else:formats["UNKNOWN" if row["chosen"]=="UNKNOWN" else "number"]+=1
    if len(groups)!=48 or any(sorted(r["task"] for r in group)!=[0,1,2] or {r["chosen"] for r in group if r["task"]<2}!={"YES","NO"} for group in groups.values()):
        raise ValueError("Incomplete complementary context")
    if set(binary.values())!={6} or len(binary)!=16 or set(family_language.values())!={18} or len(family_language)!=8:
        raise ValueError("Unbalanced family or language")
    if formats!={"YES":48,"NO":48,"number":42,"UNKNOWN":6}:raise ValueError("Invalid answer distribution")
    return {"examples":len(rows),"groups":len(groups),"answer_formats":dict(formats),
            "corpus_sha256":digest(rows),"exact_historical_prompt_overlap":0,
            "semantic_independence_verified":False,"training_performed":False}

if __name__=="__main__":
    import json
    print(json.dumps(validate(generate()),indent=2))
