"""Bounded cross-disciplinary planning with exact arithmetic and auditable checks."""
from fractions import Fraction as F
from .logos_dimension_plan import execute,bounded
from .logos_ultimate import numeric_claim
from .science import digest

# Inputs are explicit SI quantities. No inference of units from free text.
MASS=[1,0,0,0]; LENGTH=[0,1,0,0]; TIME=[0,0,1,0]; ZERO=[0,0,0,0]
ACC=[0,1,-2,0]; POWER=[1,2,-3,0]; ENERGY=[1,2,-2,0]
VOLT=[1,2,-3,-1]; RES=[1,2,-3,-2]; CURRENT=[0,0,0,1]
DENSITY=[1,-3,0,0]; VOLUME=[0,3,0,0]
SCHEMAS={
    "electric_lift":{"mass":MASS,"height":LENGTH,"gravity":ACC,"efficiency":ZERO,"voltage":VOLT,"current":CURRENT},
    "water_pump":{"density":DENSITY,"volume":VOLUME,"height":LENGTH,"gravity":ACC,"efficiency":ZERO,"power":POWER},
    "battery_resistor":{"voltage":VOLT,"resistance":RES,"energy":ENERGY,"efficiency":ZERO},
}
def step(id,operation,left,right):
    return dict(id=id,operation=operation,left=left,right=right)

def seal(data):
    return data|{"report_sha256":digest(data)}

def solve(model,facts,candidate=None):
    if model not in SCHEMAS or not isinstance(facts,dict) or set(facts)!=set(SCHEMAS[model]):
        raise ValueError("Explicit supported model and exact fact schema required")
    v={k:bounded(x) for k,x in facts.items()}
    if any(x<=0 for x in v.values()) or v["efficiency"]>1:
        raise ValueError("Positive inputs and efficiency in (0,1] required")
    if model=="electric_lift":
        steps=[step("force","multiply","mass","gravity"),step("useful_energy","multiply","force","height"),
               step("input_energy","divide","useful_energy","efficiency"),step("input_power","multiply","voltage","current"),
               step("duration","divide","input_energy","input_power")]
        useful=v["mass"]*v["gravity"]*v["height"];power=v["voltage"]*v["current"]
        expected={"useful_energy":(useful,ENERGY),"input_energy":(useful/v["efficiency"],ENERGY),
                  "input_power":(power,POWER),"duration":(useful/(v["efficiency"]*power),TIME)}
        domains=["mechanics","electricity","energy"]
        assumptions=["Constant DC input power and efficiency","Constant gravity; no net kinetic energy change"]
        formula="t = m*g*h/(eta*V*I)"
    elif model=="water_pump":
        steps=[step("mass","multiply","density","volume"),step("force","multiply","mass","gravity"),
               step("useful_energy","multiply","force","height"),step("input_energy","divide","useful_energy","efficiency"),
               step("duration","divide","input_energy","power"),step("flow","divide","volume","duration")]
        mass=v["density"]*v["volume"];useful=mass*v["gravity"]*v["height"]
        expected={"mass":(mass,MASS),"useful_energy":(useful,ENERGY),"input_energy":(useful/v["efficiency"],ENERGY),
                  "duration":(useful/(v["efficiency"]*v["power"]),TIME),
                  "flow":(v["efficiency"]*v["power"]/(v["density"]*v["gravity"]*v["height"]),[0,3,-1,0])}
        domains=["fluid_mechanics","energy","engineering"]
        assumptions=["Constant density, input power and efficiency","Static head; all additional losses included in stated efficiency"]
        formula="Q = eta*P/(rho*g*h)"
    else:
        steps=[step("available_energy","multiply","energy","efficiency"),step("current","divide","voltage","resistance"),
               step("power","multiply","voltage","current"),step("duration","divide","available_energy","power")]
        power=v["voltage"]**2/v["resistance"]
        expected={"available_energy":(v["energy"]*v["efficiency"],ENERGY),"current":(v["voltage"]/v["resistance"],CURRENT),
                  "power":(power,POWER),"duration":(v["energy"]*v["efficiency"]*v["resistance"]/v["voltage"]**2,TIME)}
        domains=["electricity","energy_storage","thermal_energy"]
        assumptions=["Ideal constant DC voltage and resistance","Efficiency denotes usable fraction of stored energy; no other loads"]
        formula="t = E*eta*R/V^2"
    plan=execute({k:{"value":str(x),"dimension":SCHEMAS[model][k]} for k,x in v.items()},steps,"duration")
    trace={r["id"]:r for r in plan["trace"]}
    answers={}
    for k,(value,dim) in expected.items():
        if trace[k]["value"]!=str(value) or trace[k]["dimension"]!=dim:raise RuntimeError("Independent algebraic cross-check failed")
        answers[k]={"value":str(value),"dimension":dim}
    correction=None
    if candidate is not None:
        if not isinstance(candidate,dict) or set(candidate)!=set(answers):raise ValueError("Candidate must contain exactly the requested quantities")
        errors=[]
        for k,item in candidate.items():
            try:valid=isinstance(item,dict) and set(item)=={"value","dimension"} and item["dimension"]==answers[k]["dimension"] and numeric_claim(item["value"])==expected[k][0]
            except ValueError:valid=False
            if not valid:errors.append(k)
        correction={"status":"corrected" if errors else "accepted","incorrect_quantities":errors}
    return seal({"status":"verified_within_model","model":model,"domains":domains,"answers":answers,"plan":plan,
                 "assumptions":assumptions,"alternative_formula":formula,"algebraic_cross_check":True,"candidate_review":correction,
                 "empirical_validation":False,"general_reasoning_qualified":False,"neural_training_performed":False})
