"""Deterministic, CPU-only teacher curriculum.
No remote API, no automatic admission of arbitrary teacher claims.
"""
from fractions import Fraction
from .logos_link import encode, decode
import json
import hashlib

TOPICS = ("fraction_addition", "linear_equation", "kinetic_energy", "mean")
LANGUAGES = ("fr", "en")
SPLITS = ("train", "validation", "transfer")

def _case(topic, n, lang):
    a, b = n+2, n%7+2
    if topic == "fraction_addition":
        x, y = Fraction(1,a), Fraction(1,a+1)
        answer = str(x+y)
        prompt = f"Calcule {x} + {y} et simplifie." if lang=="fr" else f"Calculate {x} + {y} in simplest form."
        method = "Utilise un dénominateur commun, puis simplifie." if lang=="fr" else "Use a common denominator, then simplify."
    elif topic == "linear_equation":
        c = a*(n+5)+3
        answer = str(n+5)
        prompt = f"Résous {a}x + 3 = {c}." if lang=="fr" else f"Solve {a}x + 3 = {c}."
        method = f"Soustrais 3 puis divise par {a}." if lang=="fr" else f"Subtract 3, then divide by {a}."
    elif topic == "kinetic_energy":
        answer = str(Fraction(a*b*b,2))+" J"
        prompt = f"Calcule l'énergie cinétique pour m={a} kg et v={b} m/s." if lang=="fr" else f"Find kinetic energy for m={a} kg and v={b} m/s."
        method = "Applique Ec = mv²/2." if lang=="fr" else "Apply KE = mv²/2."
    elif topic == "mean":
        values = (a,b,a+b+1)
        answer = str(Fraction(sum(values),3))
        prompt = f"Calcule la moyenne de {a}, {b} et {a+b+1}." if lang=="fr" else f"Find the mean of {a}, {b}, and {a+b+1}."
        method = "Additionne les trois valeurs puis divise par 3." if lang=="fr" else "Sum the three values and divide by 3."
    else:
        raise ValueError("Unknown topic")
    return {"topic":topic,"n":n,"language":lang,"prompt":prompt,
            "chosen":method+" "+("Réponse : " if lang=="fr" else "Answer: ")+answer,
            "expected":answer,"source":"logos-teacher-v1 deterministic arithmetic"}

def curriculum():
    # Disjoint parameter ranges; translations of a case stay in one split.
    ranges = {"train":range(1,25),"validation":range(25,31),"transfer":range(31,37)}
    return {s:[_case(t,n,l) for t in TOPICS for n in ranges[s] for l in LANGUAGES] for s in SPLITS}

def pack_curriculum():
    result={}
    for split, rows in curriculum().items():
        records=[{"k":"E","d":r["topic"],"l":r["language"],"s":r["source"],
                  "t":json.dumps({**r,"split":split},ensure_ascii=False,sort_keys=True,separators=(",",":"))} for r in rows]
        result[split]=encode(records)
    return result

def verified_examples(packet, split):
    """Only admit exact matches against locally regenerated trusted templates.
    The caller cannot upgrade an arbitrary LOGOS record's quarantine status.
    This is an arithmetic consistency check, not independent expert review.
    """
    if split not in SPLITS:
        raise ValueError("Unknown split")
    def key(row):
        return json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))
    allowed={key({**r,"split":split}):r for r in curriculum()[split]}
    output=[]
    for item in decode(packet):
        record=item["record"]
        if record["k"]!="E" or record["t"] not in allowed:
            raise ValueError("Unrecognized or altered teacher example")
        row=allowed[record["t"]]
        if (record["d"],record["l"],record["s"])!=(row["topic"],row["language"],row["source"]):
            raise ValueError("Metadata mismatch")
        output.append({**row,"id":item["id"],"split":split,
                       "verification":"deterministic_template_match",
                       "training_eligible":split=="train"})
    return output

def manifest():
    result={}
    for split, packet in pack_curriculum().items():
        rows=verified_examples(packet,split)
        raw=json.dumps(rows,ensure_ascii=False,separators=(",",":")).encode()
        result[split]={"examples":len(rows),"packet_bytes":len(packet),
                       "expanded_examples_bytes":len(raw),"sha256":hashlib.sha256(packet).hexdigest()}
    return result

if __name__=="__main__":
    print(json.dumps(manifest(),indent=2))
