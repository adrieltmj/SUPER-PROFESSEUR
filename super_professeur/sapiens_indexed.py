"""Grounded quantity references for mathematical proposals, never a semantic certificate."""
import json
import re
from .math_tools import rational
from .hybrid import Expression
from .sapiens import Step,ReasoningError,execute_plan
from .sapiens_semantic import fingerprint
from .contracts import ModelRequest
from .providers import ProviderError

TOKEN=re.compile(r"(?<![\w.,])[-+]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,30})(?:\.[0-9]{1,12})?(?![\w]|[.,][0-9])")

def quantities(question):
    if not isinstance(question,str) or not question.strip() or len(question)>2000:
        raise ReasoningError("Question length out of bounds")
    rows=[]
    for m in TOKEN.finditer(question):
        try:value=rational(m[0].replace(",",""))
        except ValueError:continue
        rows.append({"id":"N"+str(len(rows)+1),"value":str(value),"span":[m.start(),m.end()]})
        if len(rows)>32:raise ReasoningError("Too many numeric quantities")
    return rows

def indexed_plan(text,question):
    rows=quantities(question)
    if not isinstance(text,str) or len(text)>300:raise ReasoningError("Invalid expression size")
    text=text.strip()
    if text=="UNSUPPORTED":return None
    if text.startswith("Expression: "):text=text[12:]
    if not re.fullmatch(r"(?:N[1-9][0-9]?|100|[01]|[()+*/ \t-])+",text):
        raise ReasoningError("Only quantity references and allowed constants")
    # Match complete tokens. Never accept direct arbitrary literals.
    tokens=re.findall(r"N[0-9]+|[0-9]+|[()+*/-]",text)
    lookup={r["id"]:r["value"] for r in rows}
    constants={"0","1"}
    if "%" in question or re.search(r"\b(?:percent|percentage|pour cent|pourcentage)\b",question,re.I):
        constants.add("100")
    placeholders={}
    used=set();encoded=[]
    for token in tokens:
        if token.startswith("N"):
            if token not in lookup:raise ReasoningError("Unknown quantity reference")
            # Temporary integer placeholders exist only inside the bounded parser.
            placeholder=str(1000+int(token[1:]))
            placeholders[placeholder]=lookup[token]
            used.add(token);encoded.append(placeholder)
        elif token.isdigit():
            if token not in constants:raise ReasoningError("Unapproved constant")
            encoded.append(token)
        else:encoded.append(token)
    if not used:raise ReasoningError("At least one quantity reference required")
    # Joining with spaces prevents accidental concatenation of adjacent tokens.
    parsed=Expression(" ".join(encoded)).parse()
    if len(parsed.steps)>8:raise ReasoningError("At most eight operations")
    steps=[]
    for s in parsed.steps:
        inputs={k:placeholders.get(v,v) if k in ("a","b") and isinstance(v,str) else v for k,v in s.inputs.items()}
        steps.append(Step(s.id,s.tool,inputs,s.dependencies))
    return steps,sorted(used),rows

def inspect(text,question):
    plan=indexed_plan(text,question)
    if plan is None:return {"status":"unsupported_proposal"}
    steps,used,rows=plan
    r=execute_plan(steps,None)
    if r["status"]!="completed" or not all(s["verification"]["status"]=="verified" for s in r["steps"]):
        return {"status":"calculation_unresolved"}
    return {"status":"candidate","answer":r["steps"][-1]["output"]["result"],
            "trace":r["steps"],"quantities":rows,"used_quantities":used,
            "arithmetic_checked":True,"semantic_verified":False,
            "fingerprint":repr(fingerprint(steps))}

PROMPT=("Translate the problem into one arithmetic expression using ONLY the supplied quantity labels "
        "N1, N2, etc., parentheses, + - * /. Constants 0 and 1 are allowed, 100 only for percentages. "
        "Do not use the values themselves, do not simplify intermediate results. "
        "Example: 3 boxes with 8 items each and remove 2, labels N1=3,N2=8,N3=2: (N1*N2)-N3. "
        "Return one expression only, or UNSUPPORTED. Input: ")

async def propose(provider,question):
    rows=quantities(question)
    if not rows:return {"status":"no_explicit_numeric_data","model_calls":0,"verified":False}
    payload={"question":question,"quantities":rows}
    try:
        response=await provider.generate(ModelRequest(PROMPT+json.dumps(payload,ensure_ascii=False),96))
    except ProviderError:
        return {"status":"provider_unavailable","model_calls":1,"verified":False}
    try:r=inspect(response.text,question)
    except (ReasoningError,ValueError,TypeError,RecursionError):r={"status":"invalid_proposal"}
    return {**r,"model_calls":1,"provider":response.provider,"verified":False,
            "eligible_for_teaching_as_fact":False,"requires_human_review":True}
