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
from .hybrid import Expression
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

EXPRESSION_PROMPT=('Translate the math problem into ONE arithmetic expression using only numbers from the question, '
    'parentheses and + - * /. Do not calculate intermediate results. 0 and 1 are allowed; 100 only for percentages. '
    'Return just the expression, for example (3*8)-2. No words, equations, variables or code. '
    'If unsupported return UNSUPPORTED. Problem: ')

def parse_candidate(text):
    """Accept one exact expression or the existing strict JSON protocol, not arbitrary prose."""
    if not isinstance(text,str) or len(text)>4000:
        raise ReasoningError("Invalid proposal length")
    raw=text.strip()
    if raw=="UNSUPPORTED":return []
    if raw.startswith("{") or raw.startswith("```json\n"):
        # JSON remains strict; duplicate keys and extra fields are rejected.
        return parse_sequence_proposal(raw)
    if raw.startswith("Expression: "):raw=raw[len("Expression: "):]
    if len(raw)>300 or not re.fullmatch(r"[0-9.()+*/ \t-]+",raw):
        raise ReasoningError("Expected a single arithmetic expression")
    parsed=Expression(raw.strip()).parse()
    if len(parsed.steps)>8:raise ReasoningError("Proposal exceeds eight operations")
    fingerprint(parsed.steps)
    return list(parsed.steps)

def inspect_proposal(text,question):
    steps=parse_candidate(text)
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
    trials=[];candidates=[];calls=0
    for index,provider in enumerate(providers):
        # At most two calls per provider. Retry malformed syntax only, never
        # relax grounding or computational checks to increase the score.
        attempts=[]
        for attempt,prompt in enumerate((EXPRESSION_PROMPT,PROMPT),1):
            calls+=1
            try:
                response=await provider.generate(ModelRequest(prompt+json.dumps(question,ensure_ascii=False),192))
                candidate=inspect_proposal(response.text,question)
                attempts.append({"attempt":attempt,"format":"expression" if attempt==1 else "json",
                                 "provider":response.provider,"status":candidate["status"]})
                if candidate["status"]=="candidate":
                    candidates.append({"provider_index":index,**candidate})
                break
            except ProviderError:
                attempts.append({"attempt":attempt,"status":"provider_unavailable"})
                break
            except (ReasoningError,ValueError,TypeError,RecursionError):
                attempts.append({"attempt":attempt,"status":"invalid_proposal"})
        trials.append({"provider_index":index,"status":attempts[-1]["status"],
                       "provider":attempts[-1].get("provider"),"attempts":attempts})
    if len(candidates)==2:
        status="matching_candidates" if candidates[0]["expression_fingerprint"]==candidates[1]["expression_fingerprint"] else "different_candidates"
    elif candidates:status="single_candidate"
    else:status="no_candidate"
    return {"status":status,"candidates":candidates,"trials":trials,"model_calls":calls,
            "verified":False,"semantic_verified":False,"eligible_for_teaching_as_fact":False,
            "requires_human_review":True,"scope":"arithmetic checked, interpretation unverified"}
