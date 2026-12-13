"""G3: conservative secondary answer metric, frozen before archival rescoring.

Strict FOUNDATION metric remains unchanged. Accept only explicit final-answer
notation or a standalone numeric answer; do not search arbitrary intermediate
values, infer missing units, repair arithmetic, or use expected answers to parse.
"""
import re
import unicodedata
from fractions import Fraction
from .logos_omega_foundation import parse,expected,digest,UNITS
from .logos_omega_pretrained_pilot import partitions

PROTOCOL="omega-tolerant-v1"
NUM=r"[+-]?[0-9]{1,32}(?:/[0-9]{1,32}|\.[0-9]{1,32})?"
LABEL=r"(?:Réponse(?: finale)?|Answer|Final answer|Résultat(?: final)?)\s*:\s*"

def tolerant(raw,domain):
    if type(raw) is not str or not raw.strip() or len(raw)>4096:
        return None
    # Explicit marker must occur on the last nonempty line. No harvesting
    # candidate numbers from the chain of calculations.
    lines=[s.strip() for s in raw.splitlines() if s.strip()]
    text=lines[-1]
    marked=re.fullmatch(LABEL+r"(.+)",text,flags=re.IGNORECASE)
    if marked:
        text=marked.group(1).strip()
    elif len(lines)!=1:
        return None
    text=unicodedata.normalize("NFC",text).replace("−","-")
    if text.startswith("**") and text.endswith("**"):
        text=text[2:-2].strip()
    if text.endswith("."):
        text=text[:-1].strip()
    if text.startswith(r"\(") and text.endswith(r"\)"):
        text=text[2:-2].strip()
    elif text.startswith("$") and text.endswith("$"):
        text=text[1:-1].strip()
    # Remove one explicit LaTeX box and convert a simple fraction.
    box=re.fullmatch(r"\\boxed\{(.+)\}",text)
    if box:
        text=box.group(1).strip()
    text=re.sub(r"\\(?:dfrac|frac)\{([+-]?[0-9]{1,32})\}\{([0-9]{1,32})\}",r"\1/\2",text)
    text=re.sub(r"\\(?:text|mathrm)\{(J|V|m\^2)\}",r"\1",text)
    text=text.replace(r"\,", " ").replace(r"\ ", " ")
    if domain=="linear_equation":
        text=re.sub(r"^x\s*=\s*","",text,flags=re.IGNORECASE)
    elif domain=="mean":
        text=re.sub(r"^(?:M|mean|moyenne)\s*=\s*","",text,flags=re.IGNORECASE)
    unit=UNITS.get(domain,"").strip()
    if unit:
        aliases={"J":r"J|joules?","V":r"V|volts?","m²":r"m²|m\^2|m\^?\{2\}|m2"}
        text=re.sub(r"\s*(?:"+aliases[unit]+r")$", "", text).strip() if re.search(r"(?:"+aliases[unit]+r")$",text) else None
        if text is None:
            return None
    if text.count(",")==1 and "." not in text:
        text=text.replace(",",".")
    if not re.fullmatch(NUM,text):
        return None
    try:
        return Fraction(text)
    except (ValueError,ZeroDivisionError):
        return None

def rescore(predictions):
    groups=partitions()
    ids={r["id"] for rows in groups.values() for r in rows}
    if type(predictions) is not dict or set(predictions)!=ids or any(type(x) is not str for x in predictions.values()):
        raise ValueError("Complete matched development subset required")
    result={}
    for split,rows in groups.items():
        strict=relaxed=parsed=disagreements=0
        for row in rows:
            raw=predictions[row["id"]]
            target=expected(row["domain"],row["parameters"])
            s=parse(raw,row["domain"]);t=tolerant(raw,row["domain"])
            strict+=s==target
            relaxed+=t==target
            parsed+=t is not None
            disagreements+=s is not None and t is not None and s!=t
        result[split]={"total":len(rows),"strict_correct":strict,"tolerant_correct":relaxed,
                       "tolerant_parseable":parsed,"parser_disagreements":disagreements}
    return {"protocol":PROTOCOL,"partition_sha256":digest(groups),"metrics":result,
            "external_validation":False,"neural_only":True,"automatic_promotion":False}
