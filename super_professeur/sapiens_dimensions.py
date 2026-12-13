"""Exact dimensional algebra with explicit SI-compatible units.

Dimensions are length, mass, time; no affine units or automatic semantic claims.
"""
from fractions import Fraction
import re
from .hybrid import Expression
from .sapiens import Step,ReasoningError,execute_plan
from .math_tools import rational

ZERO=(0,0,0)
# factor to SI, dimensional exponents (L,M,T)
UNITS={
 "1":("1",ZERO),"%":("1/100",ZERO),
 "m":("1",(1,0,0)),"cm":("1/100",(1,0,0)),"mm":("1/1000",(1,0,0)),"km":("1000",(1,0,0)),
 "s":("1",(0,0,1)),"min":("60",(0,0,1)),"h":("3600",(0,0,1)),
 "kg":("1",(0,1,0)),"g":("1/1000",(0,1,0)),
 "m/s":("1",(1,0,-1)),"km/h":("5/18",(1,0,-1)),
 "m/s^2":("1",(1,0,-2)),"m^2":("1",(2,0,0)),"m^3":("1",(3,0,0)),
 "L":("1/1000",(3,0,0)),"mL":("1/1000000",(3,0,0)),
 "N":("1",(1,1,-2)),"J":("1",(2,1,-2)),"W":("1",(2,1,-3)),
 "Pa":("1",(-1,1,-2))
}
def unit(name):
    if not isinstance(name,str) or name not in UNITS:raise ReasoningError("Unsupported unit")
    factor,dim=UNITS[name]
    return Fraction(factor),dim

def bounded(value):
    if abs(value.numerator)>10**24 or value.denominator>10**24:
        raise ReasoningError("Quantity exceeds rational resource bound")
    return value

def calculate(quantities,expression,target_unit):
    """Inputs are explicitly confirmed by caller; no model execution."""
    if not isinstance(quantities,list) or not 1<=len(quantities)<=32:
        raise ReasoningError("Provide 1 to 32 quantities")
    values={};dims={};source={}
    for i,q in enumerate(quantities,1):
        if not isinstance(q,dict) or set(q)!={"value","unit"}:
            raise ReasoningError("Invalid quantity record")
        factor,dim=unit(q["unit"])
        val=bounded(rational(q["value"])*factor)
        key=str(1000+i)
        values[key]=str(val);dims[key]=dim
        source["N"+str(i)]={"value":q["value"],"unit":q["unit"],"si_value":str(val),"dimension":list(dim)}
    factor,target=unit(target_unit)
    if not isinstance(expression,str) or not 1<=len(expression)<=300 or not re.fullmatch(r"(?:N[1-9][0-9]?|[01]|[()+*/ \t-])+",expression):
        raise ReasoningError("Use only quantity labels, 0, 1 and arithmetic operators")
    tokens=re.findall(r"N[0-9]+|[0-9]+|[()+*/-]",expression)
    encoded=[];used=set()
    for t in tokens:
        if t.startswith("N"):
            key=str(1000+int(t[1:]))
            if key not in values:raise ReasoningError("Unknown quantity")
            encoded.append(key);used.add(t)
        elif t in ("0","1","(",")","+","-","*","/"):encoded.append(t)
        else:raise ReasoningError("Unapproved literal")
    if not used:raise ReasoningError("At least one quantity required")
    raw=Expression(" ".join(encoded)).parse()
    if len(raw.steps)>8:raise ReasoningError("At most eight operations")
    result_dims={};steps=[]
    def operand_dim(v):
        if isinstance(v,dict):return result_dims[v["$ref"].split(".")[0]]
        return dims.get(v,ZERO)
    for s in raw.steps:
        op=s.inputs["operation"];a,b=s.inputs["a"],s.inputs["b"]
        da,db=operand_dim(a),operand_dim(b)
        if op in ("add","subtract"):
            # Parser uses 0 +/- x for unary signs and a single quantity.
            if a=="0":dim=db
            elif b=="0":dim=da
            elif da!=db:raise ReasoningError("Incompatible dimensions for addition or subtraction")
            else:dim=da
        else:
            sign=1 if op=="multiply" else -1
            dim=tuple(x+sign*y for x,y in zip(da,db))
        if any(abs(x)>12 for x in dim):raise ReasoningError("Dimension exceeds bound")
        result_dims[s.id]=dim
        inputs={k:values.get(v,v) if k in ("a","b") and isinstance(v,str) else v for k,v in s.inputs.items()}
        steps.append(Step(s.id,s.tool,inputs,s.dependencies))
    if result_dims[steps[-1].id]!=target:raise ReasoningError("Result dimension does not match target unit")
    result=execute_plan(steps,None)
    if result["status"]!="completed" or not all(s["verification"]["status"]=="verified" for s in result["steps"]):
        return {"status":"calculation_unresolved","verified":False,"trace":result["steps"]}
    si=rational(result["steps"][-1]["output"]["result"])
    answer=bounded(si/factor)
    # Exact reverse conversion check.
    if answer*factor!=si:raise RuntimeError("Unit conversion cross-check failed")
    return {"status":"solved","answer":str(answer),"unit":target_unit,"si_value":str(si),
            "dimension":list(target),"quantities":source,"used_quantities":sorted(used),
            "trace":result["steps"],"arithmetic_checked":True,"dimension_checked":True,
            "verified":True,"scope":"explicit supplied quantities and expression only",
            "semantic_verified":False,"empirical_validation":False}

WORDS={
 "zero":0,"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,"nine":9,"ten":10,
 "zéro":0,"un":1,"une":1,"deux":2,"trois":3,"quatre":4,"cinq":5,"sept":7,"huit":8,"neuf":9,"dix":10
}
# Restrict to isolated single number words adjacent to explicitly supported units.
# Do not parse compound numbers (twenty five, vingt et un) or infer hidden units.
WORD=re.compile(r"(?<![\w-])("+"|".join(sorted(WORDS,key=len,reverse=True))+r")\s+(m/s\^2|km/h|m/s|m\^2|m\^3|km|cm|mm|kg|min|mL|Pa|m|g|s|h|L|N|J|W)(?![\w/^-])",re.I)
DIGIT=re.compile(r"(?<![\w.,+-])([+-]?[0-9]{1,16}(?:\.[0-9]{1,12})?)\s*(m/s\^2|km/h|m/s|m\^2|m\^3|km|cm|mm|kg|min|mL|Pa|m|g|s|h|L|N|J|W|%)(?![\w/^-])")
def extract_quantities(question):
    if not isinstance(question,str) or not question.strip() or len(question)>2000:
        raise ReasoningError("Question length out of bounds")
    rows=[]
    for pattern,kind in ((DIGIT,"digit"),(WORD,"word")):
        for m in pattern.finditer(question):
            u=m[2]
            if u not in UNITS:continue
            if kind=="word":
                # Conservative: only allow start or clearly separated punctuation,
                # or explicit simple prepositions. No suffix of compound numerals.
                prefix=question[:m.start()].rstrip()
                if prefix and not re.search(r"(?:[,:;.!?()]|\b(?:at|of|de|à|for|pendant))$",prefix,re.I):continue
                value=str(WORDS[m[1].casefold()])
            else:value=str(rational(m[1]))
            rows.append({"value":value,"unit":u,"span":[m.start(),m.end()],"text":m[0]})
    rows.sort(key=lambda r:r["span"][0])
    if len(rows)>32:raise ReasoningError("Too many quantities")
    return {"quantities":[{"id":"N"+str(i),**r} for i,r in enumerate(rows,1)],
            "scope":"restricted explicit unit syntax; extraction requires confirmation",
            "semantic_verified":False}
