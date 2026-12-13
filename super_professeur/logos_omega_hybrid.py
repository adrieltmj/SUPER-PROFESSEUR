"""OMEGA hybrid routing, with typed parsing and traceable exact computation.

Only explicit, fully matched supported requests enter the calculation tool.
The neural fallback is optional and explicitly unverified. No benchmark labels,
no arbitrary code execution, no external source admission.
"""
import re
from fractions import Fraction
from .logos_omega_reasoning import solve as structured,verify
from .logos_omega_retrieval import context
from .contracts import ModelRequest
from .providers import ProviderError

N=r"[+-]?[0-9]{1,8}(?:/[0-9]{1,8}|\.[0-9]{1,8})?"
P=r"("+N+r")"
TAIL=r"(?: Réponds uniquement par la valeur exacte avec son unité si nécessaire\.| Reply only with the exact value and its unit if required\.| Montre brièvement le calcul, puis termine par Réponse : valeur exacte avec unité si nécessaire\.| Show a short calculation, then end with Answer: exact value with unit if required\.)?"
EQ=r"(?:(?:Trouve x tel que|Find x such that|Résous|Solve) )?"+P+r"\s*x\s*([+-])\s*"+r"([0-9]{1,8}(?:/[0-9]{1,8}|\.[0-9]{1,8})?)"+r"\s*=\s*"+P+r"[.?]"
MEAN=r"(?:Quelle est la moyenne arithmétique de|What is the arithmetic mean of|Calcule la moyenne de|Find the mean of|Calcule la moyenne des nombres|Find the average of) ("+N+r"(?:,\s*"+N+r"){1,15})\s*[?.]"
FRAC=r"(?:Donne la somme exacte de|Give the exact sum of|Calcule la somme de|Find the sum of) "+P+r" (?:et|and|plus) "+P+r"[.?]"
KIN=r"(?:Une masse de "+P+r" (kg|g) se déplace à "+P+r" (m/s|km/h)\. Calcule son énergie cinétique\.|A mass of "+P+r" (kg|g) moves at "+P+r" (m/s|km/h)\. Calculate its kinetic energy\.)"
AREA=r"(?:Un rectangle mesure "+P+r" (m|cm) (?:par|sur) "+P+r" (m|cm)\. Calcule son aire\.|A rectangle measures "+P+r" (m|cm) by "+P+r" (m|cm)\. (?:Calculate|Find) its area\.)"
OHM=r"(?:Une résistance de "+P+r" (ohms|Ω|kΩ) est traversée par "+P+r" (A|mA)\. Calcule la tension\.|A "+P+r" (ohm|Ω|kΩ) resistor carries "+P+r" (A|mA)\. Calculate the voltage\.)"

def _pair(groups):
    return groups[:4] if groups[0] is not None else groups[4:]

def parse_question(question):
    if type(question) is not str or not 1<=len(question)<=1024:
        return None
    q=question.strip()
    if (m:=re.fullmatch(EQ+TAIL,q)):
        a,sign,b,c=m.groups()
        return "linear_equation",[a,str(Fraction(b)*(-1 if sign=="-" else 1)),c]
    if (m:=re.fullmatch(MEAN+TAIL,q)):
        return "mean",[x.strip() for x in m.group(1).split(",")]
    if (m:=re.fullmatch(FRAC+TAIL,q)):
        return "fraction_addition",list(m.groups())
    if (m:=re.fullmatch(KIN+TAIL,q)):
        a,u,b,v=_pair(m.groups())
        return "kinetic_energy",[str(Fraction(a)/(1000 if u=="g" else 1)),
                                 str(Fraction(b)*(Fraction(5,18) if v=="km/h" else 1))]
    if (m:=re.fullmatch(AREA+TAIL,q)):
        a,u,b,v=_pair(m.groups())
        return "rectangle_area",[str(Fraction(a)/(100 if u=="cm" else 1)),
                                 str(Fraction(b)/(100 if v=="cm" else 1))]
    if (m:=re.fullmatch(OHM+TAIL,q)):
        a,u,b,v=_pair(m.groups())
        return "ohm_law",[str(Fraction(a)*(1000 if u=="kΩ" else 1)),
                          str(Fraction(b)/(1000 if v=="mA" else 1))]
    return None

def exact(question):
    try:
        parsed=parse_question(question)
        if parsed is None:
            return {"status":"unsupported","answer":None,"neural_used":False}
        domain,operands=parsed
        proof=structured(domain,operands)
        if not verify(domain,operands,proof):
            raise RuntimeError("Internal proof mismatch")
    except (ValueError,ZeroDivisionError,OverflowError):
        return {"status":"invalid","answer":None,"neural_used":False}
    return {"status":"verified_calculation","answer":proof["answer"],"domain":domain,
            "proof":proof,"normalized_operands":operands,"mode":"tool_assisted",
            "neural_used":False,"verification_scope":"canonical arithmetic only",
            "external_validation":False}

async def respond(question,*,language="fr",student=None,allow_unverified=False):
    if type(question) is not str or not 1<=len(question)<=1024 or language not in ("fr","en"):
        raise ValueError("Invalid request")
    result=exact(question)
    if result["status"]!="unsupported":
        return result
    # Only explicit explanation requests can receive scoped concept material.
    explanation=re.fullmatch(r"(?:Explique|Explain|Définis|Define) (.{1,240})[.?]?",question.strip())
    if explanation and not re.search(r"\d",explanation.group(1)):
        c=context(explanation.group(1),language=language)
        if c["status"]=="matched":
            return {"status":"scoped_knowledge","answer":c["matches"][0]["rule"],
                    "context":c["context"],"neural_used":False,"external_validation":False}
        if c["status"]=="ambiguous":
            return {"status":"ambiguous","answer":None,"neural_used":False}
    if student is None or allow_unverified is not True:
        return {"status":"abstained","answer":None,"neural_used":False}
    try:
        raw=(await student.generate(ModelRequest(question,128))).text
    except ProviderError:
        return {"status":"unavailable","answer":None,"neural_used":True}
    if type(raw) is not str or not raw.strip() or len(raw)>4096:
        return {"status":"unavailable","answer":None,"neural_used":True}
    return {"status":"unverified_neural","answer":raw,"neural_used":True,
            "verified":False,"external_validation":False}
