"""Typed multidisciplinary planning with exact, independently checked outputs."""
from fractions import Fraction as F
from .math_tools import rational
from .science import canonical,digest
from .omega_integration import execute
from .cosmos_compute import system
from .sapiens_symbolic import linear_proof

VERSION="logos-reasoning-v1"
GOALS={
    "kinetic_energy":{"mass","velocity"},
    "series_power":{"r1","r2","voltage"},
    "weighted_mean":{"n1","n2","mean1","mean2"},
    "linear_equation":{"a","b","c"},
}
def bounded(s):
    v=rational(s)
    if abs(v)>10000 or v.denominator>10000:raise ValueError("Number exceeds bounds")
    return v

def reference(name):
    return {"$ref":name+".result"}

def step(name,op,a,b):
    return {"id":name,"tool":"arithmetic","inputs":{"operation":op,"a":a,"b":b}}

def plan(goal,inputs):
    if not isinstance(goal,str) or goal not in GOALS or not isinstance(inputs,dict) or set(inputs)!=GOALS[goal]:
        raise ValueError("Unknown goal or mismatched inputs")
    v={k:bounded(x) for k,x in inputs.items()}
    s={k:str(x) for k,x in v.items()}
    if goal=="kinetic_energy":
        if v["mass"]<=0:raise ValueError("Positive mass required")
        steps=[step("square","multiply",s["velocity"],s["velocity"]),step("product","multiply",s["mass"],reference("square")),step("answer","divide",reference("product"),"2")]
        unit="J"
        assumptions=["Classical nonrelativistic mechanics; mass in kg and signed velocity in m/s."]
    elif goal=="series_power":
        if v["r1"]<=0 or v["r2"]<=0:raise ValueError("Positive resistances required")
        steps=[step("resistance","add",s["r1"],s["r2"]),step("current","divide",s["voltage"],reference("resistance")),step("answer","multiply",s["voltage"],reference("current"))]
        unit="W";assumptions=["Ideal positive series resistances in ohms; constant voltage in V."]
    elif goal=="weighted_mean":
        if any(v[k]<=0 or v[k].denominator!=1 for k in ("n1","n2")):raise ValueError("Positive integer counts required")
        # Four OMEGA steps plus final independently computed division.
        steps=[step("sum1","multiply",s["n1"],s["mean1"]),step("sum2","multiply",s["n2"],s["mean2"]),step("total","add",reference("sum1"),reference("sum2")),step("count","add",s["n1"],s["n2"])]
        unit="input_unit";assumptions=["Disjoint groups; measurements share the same unit."]
    else:
        if not v["a"]:raise ValueError("Nonzero coefficient required")
        steps=[step("difference","subtract",s["c"],s["b"]),step("answer","divide",reference("difference"),s["a"])]
        unit="1";assumptions=["Exact rational linear equation ax+b=c."]
    result={"version":VERSION,"goal":goal,"inputs":s,"steps":steps,"unit":unit,"assumptions":assumptions,
            "selection_method":"fixed_goal_schema","free_form_goal_understood":False}
    return result|{"plan_sha256":digest(result)}

def expected(goal,v):
    if goal=="kinetic_energy":return v["mass"]*v["velocity"]**2/2
    if goal=="series_power":return v["voltage"]**2/(v["r1"]+v["r2"])
    if goal=="weighted_mean":return (v["n1"]*v["mean1"]+v["n2"]*v["mean2"])/(v["n1"]+v["n2"])
    return (v["c"]-v["b"])/v["a"]

def solve(goal,inputs):
    p=plan(goal,inputs)
    trace=execute(p["steps"],owner=None,documents=None,review=None,athena=None)
    if trace["status"]!="completed":raise RuntimeError("Bounded computation failed")
    by_id={r["id"]:r["result"]["result"] for r in trace["trace"]}
    if goal=="weighted_mean":answer=rational(by_id["total"])/rational(by_id["count"])
    else:answer=rational(by_id["answer"])
    v={k:rational(x) for k,x in p["inputs"].items()}
    if answer!=expected(goal,v):raise RuntimeError("Result cross-check mismatch")
    if goal=="linear_equation" and v["a"]*answer+v["b"]!=v["c"]:
        raise RuntimeError("Substitution failed")
    report={"plan":p,"execution":trace,"answer":str(answer),"unit":p["unit"],"formula_cross_check_passed":True,
            "external_physical_validation":False,"general_reasoning_certified":False}
    return report|{"report_sha256":digest(report)}
