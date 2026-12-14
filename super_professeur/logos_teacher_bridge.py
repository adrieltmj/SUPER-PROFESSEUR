"""LOGOS teacher bridge: deterministic lessons, checked transfer, quarantine.

An external teacher (including ChatGPT) supplies LOGOS-LINK records. Only
exactly regenerated arithmetic lessons are automatically admitted. Arbitrary
factual or scientific claims require separate expert review; no auto-admission.
"""
import hashlib
import json
from fractions import Fraction
from .logos_link import encode,decode

DOMAINS=("linear_equation","mean","fraction_addition","kinetic_energy","rectangle_area","ohm_law")
LANGUAGES=("fr","en")
SPLITS=("train","development","transfer")

def lesson(domain,n,lang):
    if domain not in DOMAINS or type(n) is not int or not 0<=n<48 or lang not in LANGUAGES:
        raise ValueError("Unsupported lesson specification")
    # Entire bilingual pair is held in one partition. Values differ from V3/V4.
    split=SPLITS[1] if n%6==1 else SPLITS[2] if n%6==4 else SPLITS[0]
    a,b,c=12+n%9,3+(n*7)%17,2+n
    if domain=="linear_equation":
        rhs=a*b+c
        question=f"{a}x + {c} = {rhs}"
        q=("Résous " if lang=="fr" else "Solve ")+question
        rule="a*x+c=r => x=(r-c)/a"
        work=f"{a}x = {rhs} - {c} = {a*b}; x = {a*b}/{a} = {b}"
        ans=str(b)
    elif domain=="mean":
        values=(a,b,c+20)
        nums=", ".join(map(str,values))
        q=("Calcule la moyenne de " if lang=="fr" else "Find the mean of ")+nums
        rule="mean=(a+b+c)/3"
        ans=str(Fraction(sum(values),3))
        work=f"({a} + {b} + {c+20}) / 3 = {sum(values)}/3 = {ans}"
    elif domain=="fraction_addition":
        x,y=Fraction(2,a+12),Fraction(3,c+24)
        q=("Additionne et simplifie " if lang=="fr" else "Add and simplify ")+f"{x} + {y}"
        rule="p/q+r/s=(p*s+r*q)/(q*s)"
        num=x.numerator*y.denominator+y.numerator*x.denominator
        den=x.denominator*y.denominator
        ans=str(Fraction(num,den))
        work=f"{x} + {y} = {num}/{den} = {ans}"
    elif domain=="kinetic_energy":
        mass,velocity=a,b+10
        q=(f"Calcule l'énergie cinétique pour m={mass} kg et v={velocity} m/s" if lang=="fr"
           else f"Find kinetic energy for m={mass} kg and v={velocity} m/s")
        rule="E=m*v^2/2"
        ans=str(Fraction(mass*velocity*velocity,2))+" J"
        work=f"E = {mass} * {velocity}^2 / 2 = {ans}"
    elif domain=="rectangle_area":
        q=(f"Calcule l'aire d'un rectangle de longueur {a} m et largeur {c} m" if lang=="fr"
           else f"Find the area of a rectangle of length {a} m and width {c} m")
        rule="A=length*width"
        ans=str(a*c)+" m²"
        work=f"A = {a} * {c} = {ans}"
    else:
        q=(f"Calcule la tension pour R={a} ohms et I={c} A" if lang=="fr"
           else f"Find voltage for R={a} ohms and I={c} A")
        rule="U=R*I"
        ans=str(a*c)+" V"
        work=f"U = {a} * {c} = {ans}"
    q+=". "+("Montre le calcul puis écris Réponse : valeur." if lang=="fr" else "Show the calculation then write Answer: value.")
    chosen=work+".\n"+("Réponse : " if lang=="fr" else "Answer: ")+ans
    row={"topic":domain,"n":n,"language":lang,"split":split,"prompt":q,"chosen":chosen,
         "rule":rule,"expected":ans,"source":"logos-exact-teacher-v5"}
    row["id"]=hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return row

def bank(split):
    if split not in SPLITS:
        raise ValueError("Invalid split")
    rows=[lesson(d,n,l) for d in DOMAINS for n in range(48) for l in LANGUAGES]
    result=[r for r in rows if r["split"]==split]
    if len({r["prompt"] for r in result})!=len(result):
        raise ValueError("Duplicate teacher prompts")
    return result

def packet(rows):
    if not rows:
        raise ValueError("Empty packet")
    return encode([{"k":"E","d":r["topic"],"l":r["language"],"s":r["source"],
                    "t":json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(",",":"))} for r in rows])

def receive(data):
    accepted=[];quarantine=[]
    for item in decode(data):
        record=item["record"]
        try:
            row=json.loads(record["t"])
            canonical=lesson(row["topic"],row["n"],row["language"])
            valid=(record["k"]=="E" and row==canonical and row["split"]=="train"
                   and (record["d"],record["l"],record["s"])==(row["topic"],row["language"],row["source"]))
        except (ValueError,TypeError,KeyError,RecursionError):
            valid=False
        if valid:
            accepted.append(canonical)
        else:
            quarantine.append({"id":item["id"],"record":record,"training_eligible":False,
                               "status":"requires_independent_review"})
    return {"accepted":accepted,"quarantine":quarantine,"automatic_promotion":False}

def explanation(row):
    trusted=lesson(row["topic"],row["n"],row["language"])
    if row!=trusted:
        raise ValueError("Unverified lesson")
    return {"question":row["prompt"],"method":row["rule"],"worked_solution":row["chosen"],
            "practice": "Refais le calcul sans regarder la solution." if row["language"]=="fr"
                        else "Repeat the calculation without looking at the solution.",
            "source":row["source"]}
