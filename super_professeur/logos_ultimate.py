"""Automatic bounded plan construction, independent algebraic checks and claim classification."""
from fractions import Fraction as F
import re
from .logos_dimension_plan import bounded,execute
from .sapiens_proofs import checked_entailment,consistency
from .science import digest
from .math_tools import rational

DIM={"mass":[1,0,0,0],"height":[0,1,0,0],"gravity":[0,1,-2,0],
     "efficiency":[0,0,0,0],"duration":[0,0,1,0],"density":[1,-3,0,0],"volume":[0,3,0,0],
     "voltage":[1,2,-3,-1],"resistance":[1,2,-3,-2]}
SCHEMAS={
    "mechanical_lift":{"mass","height","gravity","efficiency","duration"},
    "fluid_pumping":{"density","volume","height","gravity","efficiency","duration"},
    "resistor_energy":{"voltage","resistance","duration"}}
def step(name,op,left,right):return {"id":name,"operation":op,"left":left,"right":right}
def seal(data):return data|{"report_sha256":digest(data)}

def numeric_claim(value):
    # Internal results can be longer than the public input grammar (up to 512 bits).
    if not isinstance(value,str) or not re.fullmatch(r"[+-]?[0-9]{1,155}(?:/[0-9]{1,155})?",value):raise ValueError("Invalid exact result candidate")
    try:q=F(value)
    except ZeroDivisionError as exc:raise ValueError("Zero denominator") from exc
    if max(q.numerator.bit_length(),q.denominator.bit_length())>512:raise ValueError("Candidate exceeds result bounds")
    return q

def composite(facts,candidate=None):
    if not isinstance(facts,dict) or len(facts)>8:raise ValueError("Bounded fact object required")
    matches=[k for k,v in SCHEMAS.items() if set(facts)==v]
    if len(matches)!=1:
        return seal({"status":"abstained","reason":"unsupported_fact_schema","answers":None,"free_form_reasoning":False})
    model=matches[0];v={k:bounded(x) for k,x in facts.items()}
    if any(x<=0 for x in v.values()) or ("efficiency" in v and v["efficiency"]>1):
        raise ValueError("Positive inputs and efficiency <= 1 required")
    inputs={k:{"value":str(x),"dimension":DIM[k]} for k,x in v.items()}
    if model=="resistor_energy":
        steps=[step("current","divide","voltage","resistance"),step("power","multiply","voltage","current"),step("energy","multiply","power","duration")]
        p=v["voltage"]**2/v["resistance"];e=p*v["duration"]
        assumptions=["Ideal constant DC voltage and ohmic resistance","No temperature dependence"]
        second="P=V²/R; E=P*t"
    else:
        steps=[step("mass","multiply","density","volume")] if model=="fluid_pumping" else []
        steps += [step("force","multiply","mass","gravity"),step("useful","multiply","force","height"),
                  step("energy","divide","useful","efficiency"),step("power","divide","energy","duration")]
        mass=v["density"]*v["volume"] if model=="fluid_pumping" else v["mass"]
        e=(mass*v["height"])*v["gravity"]/v["efficiency"];p=e/v["duration"]
        assumptions=["Constant gravity and efficiency","No other energy losses or kinetic energy change"]
        if model=="fluid_pumping":assumptions+=["Constant fluid density; static elevation only"]
        second="E=(m*h)*g/efficiency; P=E/t"
    report=execute(inputs,steps,"energy")
    trace={r["id"]:r for r in report["trace"]}
    if trace["energy"]["value"]!=str(e) or trace["power"]["value"]!=str(p) or trace["energy"]["dimension"]!=[1,2,-2,0] or trace["power"]["dimension"]!=[1,2,-3,0]:
        raise RuntimeError("Composite cross-check failed")
    answers={"energy_j":str(e),"power_w":str(p)}
    critique=None
    if candidate is not None:
        if not isinstance(candidate,dict) or set(candidate)!=set(answers):raise ValueError("Candidate must provide energy_j and power_w")
        issues=[]
        for k,x in answers.items():
            try:valid=numeric_claim(candidate[k])==numeric_claim(x)
            except ValueError:valid=False
            if not valid:issues.append(k)
        critique={"status":"corrected" if issues else "accepted","incorrect_quantities":issues}
    return seal({"status":"verified_within_model","model":model,"answers":answers,"plan":report,
                 "alternative_method":second,"methods_agree":True,"assumptions":assumptions,"critique":critique,
                 "empirical_validation":False,"free_form_reasoning":False,"automatic_training":False})

def affine(variables,equations,goal):
    """Determine a target even when other unknowns are not identifiable."""
    if not isinstance(variables,list) or not 1<=len(variables)<=8 or any(not isinstance(x,str) or not re.fullmatch("[a-z][a-z0-9_]{0,15}",x) for x in variables) or len(set(variables))!=len(variables) or goal not in variables:
        raise ValueError("One to eight unique variables and a known target required")
    n=len(variables)
    if not isinstance(equations,list) or not 1<=len(equations)<=12:raise ValueError("One to twelve equations required")
    original=[]
    for e in equations:
        if not isinstance(e,dict) or set(e)!={"coefficients","rhs"} or not isinstance(e["coefficients"],dict) or not set(e["coefficients"])<=set(variables):raise ValueError("Invalid affine equation")
        original.append([bounded(e["coefficients"].get(k,"0")) for k in variables]+[bounded(e["rhs"])])
    # Track linear combinations of the original rows for independently verifiable certificates.
    m=len(original);rows=[r[:]+[F(int(i==j)) for j in range(m)] for i,r in enumerate(original)]
    def check_budget(row):
        if any(max(v.numerator.bit_length(),v.denominator.bit_length())>1024 for v in row):raise ValueError("Elimination exceeds arithmetic budget")
    rank=0;pivots=[]
    for col in range(n):
        pivot=next((j for j in range(rank,m) if rows[j][col]),None)
        if pivot is None:continue
        rows[rank],rows[pivot]=rows[pivot],rows[rank]
        v=rows[rank][col];rows[rank]=[x/v for x in rows[rank]];check_budget(rows[rank])
        for i in range(m):
            if i!=rank and rows[i][col]:
                v=rows[i][col];rows[i]=[x-v*y for x,y in zip(rows[i],rows[rank])];check_budget(rows[i])
        pivots.append(col);rank+=1
    def certificate(row):
        weights=row[n+1:]
        recomputed=[sum(w*r[j] for w,r in zip(weights,original)) for j in range(n+1)]
        if recomputed!=row[:n+1]:raise RuntimeError("Certificate mismatch")
        return {"weights":list(map(str,weights)),"coefficients":dict(zip(variables,map(str,recomputed[:-1]))),"rhs":str(recomputed[-1])}
    inconsistent=next((r for r in rows if not any(r[:n]) and r[n]),None)
    data={"variables":variables,"goal":goal,"rank":rank,"equation_count":m,"certificate":None,"answer":None,
          "countermodels":None,"empirical_validation":False}
    if inconsistent is not None:
        data.update(status="inconsistent",certificate=certificate(inconsistent))
    else:
        x=[F(0)]*n
        for i,j in enumerate(pivots):x[j]=rows[i][n]
        free=[i for i in range(n) if i not in pivots];target=variables.index(goal)
        goalrow=rows[pivots.index(target)] if target in pivots else None
        def valid(vec):return all(sum(a*b for a,b in zip(r[:n],vec))==r[n] for r in original)
        if not valid(x):raise RuntimeError("Particular solution failed")
        if goalrow is not None and not any(goalrow[j] for j in free):
            data.update(status="determined",answer=str(x[target]),certificate=certificate(goalrow))
        else:
            f=target if target in free else next(j for j in free if goalrow[j])
            z=[F(0)]*n;z[f]=F(1)
            for i,j in enumerate(pivots):z[j]=-rows[i][f]
            y=[a+b for a,b in zip(x,z)]
            if not valid(y) or x[target]==y[target]:raise RuntimeError("Countermodel check failed")
            data.update(status="underdetermined",countermodels=[dict(zip(variables,map(str,v))) for v in (x,y)])
    data["certificate_or_countermodels_checked"]=True
    return seal(data)

def classify(premises,conclusion):
    positive=checked_entailment(premises,conclusion)
    negative=checked_entailment(premises,["not",conclusion])
    if not positive["premises_satisfiable"]:
        data={"status":"inconsistent_premises","diagnosis":consistency(premises),"counterexample":None,"supporting_model":None}
    elif positive["entailed"]:
        data={"status":"entailed","counterexample":None,"supporting_model":negative["counterexample"]}
    elif negative["entailed"]:
        data={"status":"refuted","counterexample":positive["counterexample"],"supporting_model":None}
    else:
        data={"status":"undetermined","counterexample":positive["counterexample"],"supporting_model":negative["counterexample"]}
    return seal(data|{"scope":"bounded_propositional_logic","premises_truth_verified":False,
                      "external_fact_check_performed":False,"empirical_causality_verified":False})
