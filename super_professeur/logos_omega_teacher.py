"""OMEGA TEACHER: deterministic progressive lessons for six scoped skills.

Training-only corpus, disjoint operand ranges from OMEGA FOUNDATION. No claim
of decontamination against all pretraining data. No automatic model training.
"""
from fractions import Fraction
import hashlib
import json
from .logos_omega_knowledge import learning_path
from .logos_link import encode,decode

DOMAINS=("linear_equation","mean","fraction_addition","kinetic_energy","rectangle_area","ohm_law")
LANGS=("fr","en")
LEVELS=(1,2,3)
PER_LEVEL=300
TOTAL=len(DOMAINS)*len(LANGS)*len(LEVELS)*PER_LEVEL
UNITS={"kinetic_energy":" J","rectangle_area":" m²","ohm_law":" V"}
SOURCE="omega-exact-teacher-v1"

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def lesson(domain,level,n,language):
    if domain not in DOMAINS or type(level) is not int or level not in LEVELS or type(n) is not int or not 0<=n<PER_LEVEL or language not in LANGS:
        raise ValueError("Invalid lesson specification")
    fr=language=="fr"
    # First operand is >= 2000; this deliberately separates these examples
    # from the foundation suite (operands 2..99) and earlier small templates.
    a=2000+(level-1)*PER_LEVEL+n
    b=2+n%19
    c=3+(n*7)%23
    if domain=="linear_equation":
        x=Fraction(b if level==1 else -b if level==2 else b,c if level==3 else 1)
        k=a*x+c
        params=[a,c,str(k)]
        q=(f"Résous {a}x + {c} = {k}." if fr else f"Solve {a}x + {c} = {k}.")
        steps=[f"{a}x = {k} - {c} = {a*x}",f"x = ({a*x})/{a} = {x}"]
        wrong=k/a
        correction="Soustraire la constante avant de diviser." if fr else "Subtract the constant before dividing."
        answer=x
    elif domain=="mean":
        values=[a,a+b,a+c]+([a+b+c] if level>=2 else [])+([a+2*c] if level==3 else [])
        params=values
        nums=", ".join(map(str,values))
        q=(f"Calcule la moyenne de {nums}." if fr else f"Find the mean of {nums}.")
        answer=Fraction(sum(values),len(values))
        steps=[f"S = {' + '.join(map(str,values))} = {sum(values)}",f"M = S/{len(values)} = {answer}"]
        wrong=Fraction(sum(values),len(values)+1)
        correction="Diviser par le nombre réel de valeurs." if fr else "Divide by the actual number of values."
    elif domain=="fraction_addition":
        # The first fraction's value is >=100, even after reduction.
        p=Fraction(a,b)
        r=Fraction(c,a+1 if level>=2 else b)
        if level==3:
            r=-r
        params=[str(p),str(r)]
        q=(f"Calcule la somme de ({p}) et ({r})." if fr else f"Find the sum of ({p}) and ({r}).")
        num=p.numerator*r.denominator+r.numerator*p.denominator
        den=p.denominator*r.denominator
        answer=Fraction(num,den)
        steps=[f"({p}) + ({r}) = {num}/{den}",f"{num}/{den} = {answer}"]
        wrong=Fraction(p.numerator+r.numerator,p.denominator+r.denominator)
        if wrong==answer:
            raise RuntimeError("Counterexample unexpectedly correct")
        correction="Utiliser un dénominateur commun et respecter les signes." if fr else "Use a common denominator and preserve signs."
    elif domain=="kinetic_energy":
        v=Fraction(b,level)
        mass=Fraction(a)
        params=[a,str(v)]
        q=(f"Calcule l'énergie cinétique classique d'une masse de {a} kg à {v} m/s." if fr else f"Find the classical kinetic energy of a mass of {a} kg at {v} m/s.")
        answer=mass*v*v/2
        steps=[f"v² = ({v})² = {v*v}",f"E = {a} × {v*v}/2 = {answer} J"]
        wrong=answer*2
        correction="Ne pas oublier le facteur un demi." if fr else "Remember the factor of one half."
    elif domain=="rectangle_area":
        width=Fraction(b,level)
        params=[a,str(width)]
        q=(f"Un rectangle mesure {a} m sur {width} m. Calcule son aire." if fr else f"A rectangle measures {a} m by {width} m. Find its area.")
        answer=a*width
        steps=[f"A = L × l",f"A = {a} × ({width}) = {answer} m²"]
        wrong=2*(a+width)
        if wrong==answer:
            wrong=answer+1
        correction="L'aire est un produit, pas le périmètre." if fr else "Area is a product, not the perimeter."
    else:
        current=Fraction(b,level)
        params=[a,str(current)]
        q=(f"Pour un conducteur ohmique de {a} Ω parcouru par {current} A, calcule la tension." if fr else f"For an ohmic conductor of {a} Ω carrying {current} A, find the voltage.")
        answer=a*current
        steps=[f"U = R × I",f"U = {a} × ({current}) = {answer} V"]
        wrong=Fraction(a)/current
        if wrong==answer:
            wrong=answer+1
        correction="Multiplier la résistance par le courant." if fr else "Multiply resistance by current."
    unit=UNITS.get(domain,"")
    q+=(" Explique les étapes et donne Réponse : valeur." if fr else " Explain the steps and give Answer: value.")
    expected=str(answer)+unit
    row={"topic":domain,"level":level,"n":n,"language":language,"split":"train",
         "problem_id":digest([domain,params]),"parameters":params,"prompt":q,
         "chosen":"\n".join(steps)+("\nRéponse : " if fr else "\nAnswer: ")+expected,
         "steps":steps,"expected":expected,"counterexample":str(wrong)+unit,
         "correction":correction,"prerequisites":learning_path(domain)[:-1],
         "source":SOURCE,"training_eligible":True,"external_validation":False}
    row["id"]=digest(row)
    return row

def corpus():
    for domain in DOMAINS:
        for level in LEVELS:
            for n in range(PER_LEVEL):
                for language in LANGS:
                    yield lesson(domain,level,n,language)

def packet(rows):
    if type(rows) is not list or not 1<=len(rows)<=128:
        raise ValueError("Invalid teacher packet size")
    return encode([{"k":"E","d":r["topic"],"l":r["language"],"s":SOURCE,
                    "t":json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(",",":"))} for r in rows])

def receive(data):
    accepted=[];quarantined=[]
    for item in decode(data):
        record=item["record"]
        try:
            row=json.loads(record["t"])
            trusted=lesson(row["topic"],row["level"],row["n"],row["language"])
            valid=(row==trusted and record["k"]=="E" and record["d"]==row["topic"]
                   and record["l"]==row["language"] and record["s"]==SOURCE)
        except (ValueError,TypeError,KeyError,RecursionError):
            valid=False
        if valid:
            accepted.append(trusted)
        else:
            quarantined.append({"id":item["id"],"training_eligible":False,"status":"requires_review"})
    return {"accepted":accepted,"quarantined":quarantined,"automatic_training":False}

def independent_answer(row):
    """Separate answer recomputation from stored operands, no chosen text."""
    d=row["topic"];p=row["parameters"]
    if d=="linear_equation":
        a,b,c=map(Fraction,p)
        v=(c-b)/a
    elif d=="mean":
        v=sum(map(Fraction,p))/len(p)
    elif d=="fraction_addition":
        v=sum(map(Fraction,p))
    elif d=="kinetic_energy":
        m,s=map(Fraction,p)
        v=m*s**2/2
    else:
        a,b=map(Fraction,p)
        v=a*b
    return str(v)+UNITS.get(d,"")

def audit():
    ids=set();problems={};cells={}
    count=0
    for row in corpus():
        if row["id"] in ids or independent_answer(row)!=row["expected"] or row["counterexample"]==row["expected"]:
            raise RuntimeError("Invalid lesson")
        ids.add(row["id"])
        problems.setdefault(row["problem_id"],set()).add(row["language"])
        key=f'{row["topic"]}:{row["level"]}:{row["language"]}'
        cells[key]=cells.get(key,0)+1
        count+=1
    if count!=TOTAL or len(problems)!=TOTAL//2 or any(v!=set(LANGS) for v in problems.values()):
        raise RuntimeError("Duplicate or incomplete problem pairs")
    return {"examples":count,"unique_problem_ids":len(problems),"cells":cells,
            "arithmetic_verified":count,"external_validation":False,
            "training_performed":False,"automatic_promotion":False}

if __name__=="__main__":
    print(json.dumps(audit(),indent=2))
