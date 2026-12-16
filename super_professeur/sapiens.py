"""SAPIENS bounded reasoning, context, task decomposition and auditable execution."""
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import re
from .math_tools import rational, arithmetic, solve_linear
from .science import calculate
from .intelligence import teach
from .sapiens_verify import verified as cross_check

class ReasoningError(ValueError):
    pass

def solve_system(a,b,c,d,e,f):
    a,b,c,d,e,f=map(rational,(a,b,c,d,e,f))
    det=a*e-b*d
    if det==0:
        # Consistency of both rows, including zero-coefficient rows.
        inconsistent=(a==b==0 and c!=0) or (d==e==0 and f!=0) or a*f!=c*d or b*f!=c*e
        return {"kind":"none" if inconsistent else "infinite","verified":True}
    x=(c*e-b*f)/det
    y=(a*f-c*d)/det
    return {"kind":"unique","x":str(x),"y":str(y),"determinant":str(det),
            "verified":a*x+b*y==c and d*x+e*y==f}

def statistics(values):
    if not isinstance(values,list) or not 1<=len(values)<=100:
        raise ReasoningError("Provide 1 to 100 numbers")
    if any(not isinstance(v,str) or len(v)>25 for v in values):
        raise ReasoningError("Statistics values exceed size bound")
    nums=sorted(map(rational,values))
    if any(x.denominator>10**12 or abs(x.numerator)>10**12 for x in nums):
        raise ReasoningError("Statistics rational magnitude exceeds bound")
    n=len(nums); mean=sum(nums,Fraction(0))/n
    median=(nums[(n-1)//2]+nums[n//2])/2
    variance=sum(((x-mean)**2 for x in nums),Fraction(0))/n
    return {"count":n,"mean":str(mean),"median":str(median),"min":str(nums[0]),
            "max":str(nums[-1]),"population_variance":str(variance),"method":"exact_rational_statistics"}

# JSON logic AST, never eval or execute arbitrary code.
def logic_entailment(premises,conclusion):
    if not isinstance(premises,list) or len(premises)>12:
        raise ReasoningError("At most 12 premises")
    names=set(); nodes=0
    def validate(expr,depth=0):
        nonlocal nodes
        nodes+=1
        if nodes>128 or depth>12:
            raise ReasoningError("Logic expression exceeds bounds")
        if isinstance(expr,str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,15}",expr):
            names.add(expr);return
        if not isinstance(expr,list) or not expr or not isinstance(expr[0],str):
            raise ReasoningError("Invalid logic expression")
        op=expr[0]; args=expr[1:]
        if op not in {"not","and","or","implies","iff"} or len(args)!=(1 if op=="not" else 2):
            raise ReasoningError("Invalid logic operator or arity")
        for arg in args: validate(arg,depth+1)
    for expr in premises+[conclusion]: validate(expr)
    if len(names)>8: raise ReasoningError("At most eight variables")
    def val(expr,env):
        if isinstance(expr,str): return env[expr]
        op,*args=expr; a=val(args[0],env)
        if op=="not": return not a
        b=val(args[1],env)
        return {"and":a and b,"or":a or b,"implies":not a or b,"iff":a==b}[op]
    ordered=sorted(names); models=0; counter=None
    for row in product((False,True),repeat=len(ordered)):
        env=dict(zip(ordered,row))
        if all(val(p,env) for p in premises):
            models+=1
            if not val(conclusion,env) and counter is None: counter=env
    return {"entailed":counter is None,"premises_satisfiable":models>0,
            "satisfying_assignments":models,"assignments_checked":2**len(ordered),
            "counterexample":counter,"method":"exhaustive_propositional_truth_table"}

@dataclass(frozen=True)
class Step:
    id: str
    tool: str
    inputs: dict
    dependencies: tuple[str,...]=()

TOOLS={"arithmetic","linear","linear_system","statistics","logic","science","retrieve"}

def ordered_steps(steps):
    if not isinstance(steps,(list,tuple)) or not 1<=len(steps)<=12: raise ReasoningError("1 to 12 steps required")
    mapping={}
    for s in steps:
        if (not isinstance(s,Step) or not isinstance(s.id,str) or not isinstance(s.tool,str)
                or not isinstance(s.inputs,dict) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}",s.id)
                or s.id in mapping or s.tool not in TOOLS):
            raise ReasoningError("Invalid or duplicate step")
        if (not isinstance(s.dependencies,(tuple,list)) or len(s.dependencies)>12
                or any(not isinstance(dep,str) for dep in s.dependencies)
                or len(set(s.dependencies))!=len(s.dependencies)):
            raise ReasoningError("Invalid dependencies")
        mapping[s.id]=s
    visiting=set(); done=set(); ordered=[]
    def visit(key):
        if key in done:return
        if key in visiting or key not in mapping: raise ReasoningError("Cyclic or missing dependency")
        visiting.add(key)
        for dep in mapping[key].dependencies:visit(dep)
        visiting.remove(key);done.add(key);ordered.append(mapping[key])
    for key in mapping:visit(key)
    return ordered

def resolve_inputs(value,dependencies,results,depth=0,_budget=None):
    if _budget is None: _budget=[1024]
    _budget[0]-=1
    if _budget[0]<0: raise ReasoningError("Input node budget exceeded")
    if depth>12: raise ReasoningError("Input nesting exceeds bounds")
    if isinstance(value,dict):
        if "$ref" in value:
            if set(value)!={"$ref"} or not isinstance(value["$ref"],str):
                raise ReasoningError("Invalid reference")
            parts=value["$ref"].split(".")
            if len(parts)!=2 or parts[0] not in dependencies:
                raise ReasoningError("Reference must target declared dependency and scalar output")
            result=results[parts[0]]
            if parts[1] not in result or type(result[parts[1]]) not in (str,int,bool):
                raise ReasoningError("Reference output unavailable")
            return str(result[parts[1]])
        return {k:resolve_inputs(v,dependencies,results,depth+1,_budget) for k,v in value.items()}
    if isinstance(value,list):
        return [resolve_inputs(v,dependencies,results,depth+1,_budget) for v in value]
    return value

def execute_tool(tool,inputs,knowledge):
    try:
        if tool=="arithmetic": return arithmetic(**inputs)
        if tool=="linear": return solve_linear(**inputs)
        if tool=="linear_system": return solve_system(**inputs)
        if tool=="statistics": return statistics(**inputs)
        if tool=="logic": return logic_entailment(**inputs)
        if tool=="science": return calculate(**inputs)
        if tool=="retrieve":
            if knowledge is None: raise ReasoningError("Knowledge backend unavailable")
            return teach(knowledge,**inputs)
    except (TypeError,ValueError,KeyError,ZeroDivisionError) as exc:
        raise ReasoningError("Invalid inputs for "+tool) from exc
    raise ReasoningError("Unknown tool")

def execute_plan(steps,knowledge):
    ordered=ordered_steps(steps);results={};trace=[]
    for s in ordered:
        inputs=None
        verification={"status":"not_checked","method":"no_successful_result"}
        if any(results[d].get("status") in {"failed","blocked","insufficient_evidence"} for d in s.dependencies):
            result={"status":"blocked","reason":"Dependency unavailable"}
        else:
            try:
                inputs=resolve_inputs(s.inputs,s.dependencies,results)
                result=execute_tool(s.tool,inputs,knowledge)
                if not isinstance(result,dict): raise ReasoningError("Invalid tool result")
                verification=cross_check(s.tool,inputs,result)
                if (verification["status"]=="mismatch"
                        or (s.tool!="retrieve" and verification["status"]!="verified")):
                    result={"status":"failed","reason":"Independent computational cross-check failed"}
            except ReasoningError as exc:
                result={"status":"failed","reason":str(exc)}
        results[s.id]=result
        trace.append({"id":s.id,"tool":s.tool,"dependencies":list(s.dependencies),"output":result,"resolved_inputs":inputs,"verification":verification})
    complete=all(r.get("status") not in {"failed","blocked","insufficient_evidence"} for r in results.values())
    return {"status":"completed" if complete else "partial","steps":trace,
            "scope":"bounded_deterministic_reasoning","general_intelligence_validated":False}

def decompose(goal,domain=None):
    if not isinstance(goal,str) or not goal.strip() or len(goal)>300:
        raise ReasoningError("Invalid goal")
    # A transparent deterministic plan, not a natural-language theorem prover.
    return {"goal":goal,"domain":domain,"steps":[
        {"id":"define","action":"Définir le problème, les données et le résultat attendu."},
        {"id":"retrieve","action":"Chercher les références pertinentes et leurs limites."},
        {"id":"model","action":"Choisir un modèle ou une méthode adaptée."},
        {"id":"solve","action":"Résoudre avec des calculs ou des arguments explicites."},
        {"id":"verify","action":"Vérifier les hypothèses, unités et résultats."},
        {"id":"transfer","action":"Proposer un problème inédit à résoudre sans aide."}],
        "status":"template_plan","automatically_executable":False}
