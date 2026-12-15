"""Preregistered bounded predictions and exact reproduction; no empirical certification."""
from fractions import Fraction as F
from itertools import combinations
from .science import digest
from .genesis_discovery import points,number
from .genesis_hypotheses import hypotheses,evaluate

VERSION="genesis-preregister-v1"

def register(training,validation,test_x,tolerance="0"):
    if not isinstance(test_x,list) or not 2<=len(test_x)<=16:
        raise ValueError("Expected 2–16 future measurement locations")
    grid=sorted(map(number,test_x))
    if len(set(grid))!=len(grid):raise ValueError("Duplicate test point")
    fitted=hypotheses(training,validation,tolerance=tolerance)
    seen={F(r["x"]) for r in fitted["training"]+fitted["validation"]}
    if seen&set(grid):raise ValueError("Test overlaps fitting or validation")
    models=[]
    for r in fitted["families"]:
        family=r["family"]
        if family=="inverse" and 0 in grid:continue
        c=list(map(F,r["coefficients"]))
        models.append({"family":family,"coefficients":r["coefficients"],
                       "predictions":[str(evaluate(family,c,x)) for x in grid]})
    data={"version":VERSION,"training":fitted["training"],"validation":fitted["validation"],
          "test_x":list(map(str,grid)),"tolerance":fitted["tolerance"],"models":models,
          "selection_sha256":fitted["report_sha256"],"measurement_executed":False,
          "independent_timestamp_verified":False}
    return data|{"commitment_sha256":digest(data)}

def verify_registration(registration):
    if not isinstance(registration,dict) or registration.get("version")!=VERSION:
        raise ValueError("Unknown registration")
    try:
        expected=register(registration["training"],registration["validation"],registration["test_x"],registration["tolerance"])
    except (KeyError,TypeError) as exc:raise ValueError("Invalid registration") from exc
    if registration!=expected:raise ValueError("Registration mismatch")
    return expected

def compare(registration,observations):
    reg=verify_registration(registration)
    measured=points(observations,2)
    if [str(x) for x,y in measured]!=reg["test_x"]:raise ValueError("Measurements must match registered grid")
    tolerance=F(reg["tolerance"]);rows=[]
    for model in reg["models"]:
        errors=[y-F(p) for (_,y),p in zip(measured,model["predictions"])]
        failed=[i for i,e in enumerate(errors) if abs(e)>tolerance]
        rows.append({"family":model["family"],"residuals":list(map(str,errors)),
                     "mse":str(sum(e*e for e in errors)/len(errors)),
                     "failed_indices":failed,
                     "status":"fails_declared_tolerance" if failed else "not_refuted_by_supplied_observations"})
    data={"registration_sha256":reg["commitment_sha256"],
          "observations":[{"x":str(x),"y":str(y)} for x,y in measured],
          "comparisons":rows,"data_provenance_verified":False,"scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}

def reproduce(registration,report):
    if not isinstance(report,dict) or "observations" not in report:raise ValueError("Invalid report")
    expected=compare(registration,report["observations"])
    return {"matches":expected==report,"expected_report_sha256":expected["report_sha256"],
            "same_implementation_reexecution":True,"independent_replication":False}

def independent_check(registration,observations,external_predictions,declared_reviewer):
    reg=verify_registration(registration)
    if not isinstance(declared_reviewer,str) or not 1<=len(declared_reviewer.strip())<=120:
        raise ValueError("Reviewer declaration required")
    if not isinstance(external_predictions,dict) or set(external_predictions)!={m["family"] for m in reg["models"]}:
        raise ValueError("Every registered model needs external predictions")
    comparisons=[]
    for m in reg["models"]:
        values=external_predictions[m["family"]]
        if not isinstance(values,list) or len(values)!=len(reg["test_x"]):raise ValueError("Invalid prediction count")
        # Exact rational comparison, bounded input sizes.
        from .math_tools import rational
        actual=list(map(rational,values))
        comparisons.append({"family":m["family"],"matches":actual==list(map(F,m["predictions"]))})
    observed=compare(reg,observations)
    data={"declared_reviewer":declared_reviewer.strip(),"registration_sha256":reg["commitment_sha256"],
          "external_predictions_sha256":digest(external_predictions),"comparison":comparisons,
          "all_predictions_match":all(r["matches"] for r in comparisons),
          "observation_report_sha256":observed["report_sha256"],"reviewer_identity_verified":False,
          "independent_method_verified":False,"scientific_claim_verified":False,"eligible_for_teaching_as_fact":False}
    return data|{"report_sha256":digest(data)}

def optimize(registration,costs,budget,max_measurements=4):
    reg=verify_registration(registration)
    if not isinstance(costs,list) or len(costs)!=len(reg["test_x"]) or type(max_measurements) is not int or not 1<=max_measurements<=4:
        raise ValueError("Invalid experiment cost grid")
    costs=list(map(number,costs));cap=number(budget)
    if cap<=0 or any(c<=0 for c in costs):raise ValueError("Positive costs and budget required")
    pairs=list(combinations(reg["models"],2));tol=F(reg["tolerance"])
    coverage=[]
    for i in range(len(costs)):
        coverage.append({j for j,(a,b) in enumerate(pairs) if abs(F(a["predictions"][i])-F(b["predictions"][i]))>2*tol})
    best=(0,F(0),());checked=0
    for n in range(1,min(max_measurements,len(costs))+1):
        for idx in combinations(range(len(costs)),n):
            cost=sum(costs[i] for i in idx)
            if cost>cap:continue
            checked+=1
            count=len(set().union(*(coverage[i] for i in idx)))
            if (-count,cost,idx)<(-best[0],best[1],best[2]):best=(count,cost,idx)
    data={"registration_sha256":reg["commitment_sha256"],"selected_x":[reg["test_x"][i] for i in best[2]],
          "cost":str(best[1]),"budget":str(cap),"distinguished_pairs":best[0],"total_pairs":len(pairs),
          "feasible_subsets_checked":checked,"optimal_for_declared_finite_grid":True,
          "objective":"maximize_distinct_model_pairs_then_minimize_cost",
          "experiment_executed":False,"statistical_power_estimated":False}
    return data|{"report_sha256":digest(data)}
