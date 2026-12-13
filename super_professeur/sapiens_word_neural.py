"""Unverified arithmetic proposals for unfamiliar word problems.

Arithmetic identities are checked; neither numeric grounding nor agreement proves
that the model interpreted the question correctly.
"""
import json
import re
from fractions import Fraction
from .contracts import ModelRequest
from .providers import ProviderError
from .sapiens import execute_plan,ReasoningError
from .sapiens_semantic import parse_sequence_proposal,fingerprint
from .math_tools import rational

PROMPT=('Translate the math word problem into arithmetic. Return ONLY JSON. '
        'Use at most eight operations add, subtract, multiply, divide. '
        'Use numeric strings, and @1 for the first result, @2 for the second. '
        'Use numbers stated in the question. For a percentage you may use 100; '
        '0 and 1 are allowed mathematical constants. Do not invent other numbers. '
        'Example: "3 boxes with 8 items each, then remove 2" -> '
        '{"ops":[{"op":"multiply","a":"3","b":"8"},{"op":"subtract","a":"@1","b":"2"}]}. '
        'If unsupported, return {"unsupported":true}. Question: ')

def grounded_numbers(question):
    numbers=set()
    # Avoid splitting a formatted thousands group or decimal into smaller literals.
    pattern=r"(?<![\w.,])[-+]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,30})(?:\.[0-9]{1,12})?(?![\w]|[.,][0-9])"
    for match in re.finditer(pattern,question):
        try:numbers.add(rational(match[0].replace(",","")))
        except ValueError:continue
    allowed=set(numbers)|{Fraction(0),Fraction(1)}
    if "%" in question or re.search(r"\b(?:percent|pour cent|percentage|pourcentage)\b",question,re.I):
        allowed.add(Fraction(100))
    return numbers,allowed

def inspect_proposal(text,question):
    steps=parse_sequence_proposal(text)
    if not steps:return {"status":"unsupported_proposal"}
    numbers,allowed=grounded_numbers(question)
    literal=set()
    for step in steps:
        for key in ("a","b"):
            value=step.inputs[key]
            if isinstance(value,str):literal.add(rational(value))
    if not literal<=allowed or not literal&numbers:
        return {"status":"ungrounded_operands"}
    result=execute_plan(steps,None)
    if result["status"]!="completed" or not all(s["verification"]["status"]=="verified" for s in result["steps"]):
        return {"status":"calculation_unresolved"}
    # This is an internal pure calculation, not execution of any external action.
    return {"status":"candidate","answer":result["steps"][-1]["output"]["result"],
            "trace":result["steps"],"arithmetic_checked":True,
            "semantic_verified":False,"expression_fingerprint":repr(fingerprint(steps))}

async def word_candidates(providers,question):
    if not isinstance(question,str) or not question.strip() or len(question)>2000:
        raise ReasoningError("Word problem must contain 1 to 2000 characters")
    if not 1<=len(providers)<=2:raise ReasoningError("One or two providers required")
    numbers,_=grounded_numbers(question)
    if not numbers:
        return {"status":"no_explicit_numeric_data","candidates":[],"trials":[],"model_calls":0,"verified":False}
    trials=[];candidates=[]
    for index,provider in enumerate(providers):
        try:
            response=await provider.generate(ModelRequest(PROMPT+json.dumps(question,ensure_ascii=False),192))
            candidate=inspect_proposal(response.text,question)
            trials.append({"provider_index":index,"provider":response.provider,"status":candidate["status"]})
            if candidate["status"]=="candidate":candidates.append({"provider_index":index,**candidate})
        except ProviderError:trials.append({"provider_index":index,"status":"provider_unavailable"})
        except (ReasoningError,ValueError,TypeError,RecursionError):trials.append({"provider_index":index,"status":"invalid_proposal"})
    if len(candidates)==2:
        status="matching_candidates" if candidates[0]["expression_fingerprint"]==candidates[1]["expression_fingerprint"] else "different_candidates"
    elif candidates:status="single_candidate"
    else:status="no_candidate"
    return {"status":status,"candidates":candidates,"trials":trials,"model_calls":len(trials),
            "verified":False,"semantic_verified":False,"eligible_for_teaching_as_fact":False,
            "requires_human_review":True,"scope":"arithmetic checked, interpretation unverified"}
