"""Explicit bilingual word-problem grammar; exact plans, not general language understanding."""
import re
from .hybrid import normal,Parsed,NUM
from .sapiens import Step,ReasoningError
from .math_tools import rational

POS=r"[0-9]{1,16}(?:\.[0-9]{1,12})?"
COUNT=r"[0-9]{1,12}"
def make(operations,intent):
    steps=[]
    for i,(op,a,b) in enumerate(operations,1):
        deps=[]
        def operand(value):
            if value.startswith("@"):
                ident="s"+value[1:]
                if ident not in deps:deps.append(ident)
                return {"$ref":ident+".result"}
            return value
        steps.append(Step("s"+str(i),"arithmetic",{"operation":op,"a":operand(a),"b":operand(b)},tuple(deps)))
    return Parsed(tuple(steps),"result",intent)

def parse_word_problem(question):
    q=normal(question).rstrip("?!").strip()
    m=re.fullmatch(r"(?:calcule |calculate |what is )?("+POS+r")\s*% (?:de|of) ("+NUM+r")",q)
    if m:return make([("divide",m[1],"100"),("multiply","@1",m[2])],"percentage")
    m=re.fullmatch(r"(?:prix de|price of) ("+POS+r") (?:avec une réduction de|after a discount of) ("+POS+r")\s*%",q)
    if m:
        if rational(m[2])>100:raise ReasoningError("Discount must not exceed 100 percent")
        return make([("divide",m[2],"100"),("multiply",m[1],"@1"),("subtract",m[1],"@2")],"discount")
    m=re.fullmatch(r"(?:augmente|increase) ("+POS+r") (?:de|by) ("+POS+r")\s*%",q)
    if m:return make([("divide",m[2],"100"),("multiply",m[1],"@1"),("add",m[1],"@2")],"percentage_increase")
    m=re.fullmatch(r"(?:partage|share) ("+POS+r") (?:équitablement entre|equally among) ("+COUNT+r") (?:personnes|people)",q)
    if m:return make([("divide",m[1],m[2])],"equal_share")
    m=re.fullmatch(r"(?:coût de|cost of) ("+COUNT+r") (?:articles|items) (?:à|at) ("+POS+r") (?:chacun|each)",q)
    if m:return make([("multiply",m[1],m[2])],"unit_price")
    m=re.fullmatch(r"(?:prix unitaire de|unit price of) ("+COUNT+r") (?:articles coûtant|items costing) ("+POS+r") (?:au total|in total)",q)
    if m:return make([("divide",m[2],m[1])],"unit_rate")
    m=re.fullmatch(r"(?:total de|total of) ("+COUNT+r") (?:boîtes de|boxes of) ("+COUNT+r") (?:objets|items) (?:et|and) ("+COUNT+r") (?:objets supplémentaires|extra items)",q)
    if m:return make([("multiply",m[1],m[2]),("add","@1",m[3])],"inventory_total")
    return None
