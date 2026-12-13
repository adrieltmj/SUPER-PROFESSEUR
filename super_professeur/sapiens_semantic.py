"""Conservative semantic agreement for explicitly recognized arithmetic goals.

Never certify free-form interpretation from model consensus alone.
"""
import json
import re
from fractions import Fraction
from .contracts import ModelRequest
from .providers import ProviderError
from .sapiens import Step, ReasoningError, ordered_steps
from .sapiens_planner import reject_duplicate_keys, validate_step
from .hybrid import parse_question, normal, NUM, Parsed

MAX_STEPS=8
OP_WORDS={"ajoute":"add","additionne":"add","add":"add","soustrais":"subtract","subtract":"subtract","multiplie":"multiply","multiply":"multiply","divise":"divide","divide":"divide"}

def sequence(question):
    """Parse explicit sequential commands; preserve operand order and dependencies."""
    q=normal(question).rstrip("?!").strip()
    parts=re.split(r"\s*(?:,\s*)?\b(?:puis|then)\b\s+",q)
    if len(parts)<2 or not parts[0].strip():return None
    if len(parts)>MAX_STEPS:raise ReasoningError("Too many sequential commands")
    initial=parse_question(parts[0])
    if initial is None or initial.intent!="arithmetic":
        return None
    steps=list(initial.steps)
    if len(steps)>=MAX_STEPS:raise ReasoningError("Sequence exceeds step bound")
    for part in parts[1:]:
        m=re.fullmatch(r"(ajoute|additionne|add|soustrais|subtract|multiplie|multiply|divise|divide)\s+(?:(?:le résultat|the result)\s+)?(?:(?:par|by)\s+)?("+NUM+r")(?:\s+(?:au résultat|du résultat|to the result|from the result))?",part)
        if not m:return None
        op=OP_WORDS[m[1]]
        # Reject ambiguous combinations of prepositions and operations rather than guessing.
        if op in ("multiply","divide") and not re.search(r"\b(?:par|by)\b",part):return None
        if op in ("add","subtract") and re.search(r"\b(?:par|by)\b",part):return None
        if op=="add" and re.search(r"\b(?:du résultat|from the result)\b",part):return None
        if op=="subtract" and re.search(r"\b(?:au résultat|to the result)\b",part):return None
        previous=steps[-1].id
        steps.append(Step("s"+str(len(steps)+1),"arithmetic",{"operation":op,"a":{"$ref":previous+".result"},"b":m[2]},(previous,)))
        if len(steps)>MAX_STEPS:raise ReasoningError("Sequence exceeds step bound")
    return Parsed(tuple(steps),"result","arithmetic_sequence")

def expected_plan(goal):
    parsed=sequence(goal)
    if parsed is None:parsed=parse_question(goal)
    if parsed is None or parsed.intent not in ("arithmetic","arithmetic_sequence") or len(parsed.steps)>MAX_STEPS:return None
    return parsed

def fingerprint(steps):
    """Canonical expression tree, allowing commutation only for add/multiply.

    Reject unused operations and invalid/undeclared references. No algebraic
    equivalence or matching final number is used as a proxy for intended task.
    """
    ordered=ordered_steps(steps)
    nodes={};used=set()
    for s in ordered:
        if s.tool!="arithmetic":raise ReasoningError("Arithmetic only")
        validate_step(s)
        refs=set()
        def node(value):
            if isinstance(value,dict):
                ident,field=value["$ref"].split(".")
                if field!="result" or ident not in nodes:raise ReasoningError("Invalid result reference")
                refs.add(ident);used.add(ident)
                return nodes[ident]
            return ("number",str(Fraction(value)))
        left,right=node(s.inputs["a"]),node(s.inputs["b"])
        if refs!=set(s.dependencies):raise ReasoningError("Unused declared dependency")
        op=s.inputs["operation"]
        if op in ("add","multiply") and repr(left)>repr(right):left,right=right,left
        nodes[s.id]=(op,left,right)
    roots=set(nodes)-used
    if len(roots)!=1:raise ReasoningError("Plan must have exactly one output")
    return nodes[roots.pop()]

def parse_sequence_proposal(text):
    if not isinstance(text,str) or len(text)>4000:raise ReasoningError("Invalid response length")
    text=text.strip()
    if text.startswith("```json\n") and text.endswith("\n```"):text=text[8:-4].strip()
    try:data=json.loads(text,object_pairs_hook=reject_duplicate_keys)
    except (ValueError,RecursionError) as exc:raise ReasoningError("Invalid proposal JSON") from exc
    if data=={"unsupported":True} and type(data.get("unsupported")) is bool:return []
    if not isinstance(data,dict) or set(data)!={"ops"} or not isinstance(data["ops"],list) or not 1<=len(data["ops"])<=MAX_STEPS:
        raise ReasoningError("Invalid operations list")
    steps=[]
    for i,item in enumerate(data["ops"],1):
        if not isinstance(item,dict) or set(item)!={"op","a","b"} or not all(isinstance(v,str) for v in item.values()):
            raise ReasoningError("Invalid operation record")
        deps=[]
        def operand(value):
            if value.startswith("@"):
                if not re.fullmatch(r"@[1-8]",value) or int(value[1:])>=i:
                    raise ReasoningError("Invalid forward reference")
                ident="s"+value[1:]
                if ident not in deps:deps.append(ident)
                return {"$ref":ident+".result"}
            return value
        step=Step("s"+str(i),"arithmetic",{"operation":item["op"],"a":operand(item["a"]),"b":operand(item["b"])},tuple(deps))
        validate_step(step);steps.append(step)
    fingerprint(steps)
    return steps

PROMPT=('Convert a task into arithmetic operations only. Return JSON only. '
        'Example "add 2 and 3 then multiply the result by 4": '
        '{"ops":[{"op":"add","a":"2","b":"3"},{"op":"multiply","a":"@1","b":"4"}]}. '
        'Allowed operations add, subtract, multiply, divide. Numeric strings; @1 means first result. '
        'If unrelated to arithmetic return {"unsupported":true}. Task: ')

async def guarded_proposal(providers,goal):
    if not 1<=len(providers)<=2:raise ReasoningError("One or two providers required")
    try:expected=expected_plan(goal)
    except ReasoningError:expected=None
    if expected is None:
        return {"status":"unsupported_goal","model_calls":0,"steps":[],"executed":False,"verified":False}
    target=fingerprint(expected.steps)
    trials=[]
    selected=None
    for provider in providers:
        try:
            response=await provider.generate(ModelRequest(PROMPT+json.dumps(goal,ensure_ascii=False),192))
            candidate=parse_sequence_proposal(response.text)
            matches=bool(candidate) and fingerprint(candidate)==target
            trials.append({"provider":response.provider,"status":"matches_recognized_goal" if matches else "semantic_mismatch"})
            if matches and selected is None:selected=candidate
        except ProviderError:trials.append({"status":"provider_unavailable"})
        except ReasoningError:trials.append({"status":"invalid_model_plan"})
    return {"status":"matched_proposal" if selected else "no_matching_proposal",
            "model_calls":len(trials),"trials":trials,
            "steps":[{"id":s.id,"tool":s.tool,"inputs":s.inputs,"dependencies":list(s.dependencies)} for s in (selected or [])],
            "executed":False,"verified":False,"semantic_scope":"recognized_arithmetic_grammar_only",
            "requires_explicit_execution":True}
