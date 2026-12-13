"""GENESIS II: sparse hypothesis search with explicitly declared SI dimensions.

Coefficient dimensions are constrained before numerical fitting. Homogeneity
does not prove a physical law. Supports only multiplicative SI conversions.
"""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from .genesis_discovery import parse,basis,fit_candidates,mse,predict,discriminating_point,PARTS
from .science import digest
from .sapiens_dimensions import unit
from .sapiens import ReasoningError

VERSION="genesis-dimensional-v1"
MAX_COEFFICIENT_UNITS=12

def checked_unit(name):
    try:return unit(name)
    except ReasoningError as exc:raise ValueError("Unsupported laboratory unit") from exc

def required_dimension(power,input_dimensions,output_dimension):
    return tuple(output_dimension[j]-sum(p*d[j] for p,d in zip(power,input_dimensions)) for j in range(3))

def discover_dimensioned(request):
    return _discover(request,multivariate=False)

def _discover(request,*,multivariate):
    if not isinstance(request,dict) or set(request)!={"experiment","input_units","output_unit","coefficient_units"}:
        raise ValueError("Explicit input, output and coefficient units required")
    if multivariate:
        from .genesis_multivariate import parse as parse_multi, search, next_measurement
        n,degree,max_terms,tolerance,groups=parse_multi(request["experiment"])
    else:
        n,degree,max_terms,tolerance,groups=parse(request["experiment"])
    units=request["input_units"];allowed=request["coefficient_units"]
    if not isinstance(units,list) or len(units)!=n:
        raise ValueError("One unit per input variable required")
    if not isinstance(allowed,list) or not 1<=len(allowed)<=MAX_COEFFICIENT_UNITS:
        raise ValueError("Declare one to twelve coefficient units")
    input_specs=[checked_unit(u) for u in units]
    out_factor,out_dim=checked_unit(request["output_unit"])
    coefficients={}
    for name in allowed:
        factor,dim=checked_unit(name)
        if dim in coefficients:
            raise ValueError("Declare only one coefficient unit per dimension")
        coefficients[dim]=(name,factor)
    input_dims=[d for _,d in input_specs]
    all_powers=basis(n,degree)
    required={p:required_dimension(p,input_dims,out_dim) for p in all_powers}
    eligible=[p for p in all_powers if required[p] in coefficients]
    normalized={k:[(tuple(v*f for v,(f,_) in zip(x,input_specs)),y*out_factor) for x,y in groups[k]] for k in PARTS}
    # Apply explicit post-conversion resource bounds before rational fitting.
    if any(abs(v.numerator)>10**12 or v.denominator>10**12 for rows in normalized.values() for x,y in rows for v in (*x,y)):
        raise ValueError("Converted quantity exceeds resource bounds")
    tolerance_si=tolerance*out_factor
    train,validation,test=(normalized[k] for k in PARTS)
    if multivariate:
        ranked,raw_metrics,stats=search(train,validation,n,degree,max_terms,allowed_powers=eligible)
        metrics={m:(v[1],v[0]) for m,v in raw_metrics.items()}
        attempted,singular=stats["attempted_supports"],stats["singular_supports"]
    else:
        ranked,metrics,attempted,singular=fit_candidates(train,validation,n,degree,max_terms,allowed_powers=eligible)
    report={"protocol":"genesis-dimensional-multivariate-v1" if multivariate else VERSION,"request":request,"request_sha256":digest(request),
            "dimensions_order":["length","mass","time"],"input_dimensions":[list(d) for d in input_dims],
            "output_dimension":list(out_dim),"coefficient_unit_policy":"caller_declared_dimensions_only",
            "basis":[{"powers":list(p),"required_coefficient_dimension":list(required[p]),
                      "eligible":p in eligible} for p in all_powers],
            "search":{"eligible_monomials":len(eligible),"rejected_monomials":len(all_powers)-len(eligible),
                      "attempted_supports":attempted,"singular_supports":singular,"unique_models":len(ranked)},
            "status":"no_admissible_identifiable_model","selected_model":None,"alternative":None,
            "dimension_checked":False,"within_preregistered_rmse_tolerance":False,
            "physical_validation":False,"scientific_discovery_verified":False,"independently_validated":False,
            "eligible_for_teaching_as_fact":False,
            "limitations":["Unit declarations are supplied by the user; dimensional homogeneity is necessary but not sufficient.",
                           "Only length, mass, time and supported multiplicative units; no affine units.",
                           "Only sparse polynomials within the declared degree and coefficient-unit family.",
                           "Data splits and tolerance are not independently verified.",
                           "Coordinate bounds do not guarantee an experiment is physically feasible."],
            "method_for_learner":["Convert all observations to SI units.",
                                  "Subtract each monomial dimension from the output dimension to obtain the required coefficient dimension.",
                                  "Discard monomials lacking an authorized coefficient dimension.",
                                  "Fit on training observations and compare on validation observations.",
                                  "Evaluate the chosen model on reserved test observations and reproduce with original units.",
                                  "Check assumptions and carry out independent experiments before teaching a relation as a law."]}
    if multivariate:
        report["search"].update(stats)
        report["limitations"].append("Three or four variables; a heuristic beam may miss better admissible supports.")
        report["method_for_learner"].insert(3,"For a large admissible basis, expand supports using training error only and rank evaluated models by validation error.")
    def encode_model(model):
        result=[]
        for p,c in model:
            dim=required[p]
            if c==0:
                # Exact zero can be represented in the output unit, regardless of basis.
                result.append({"powers":[0]*n,"coefficient_si":"0","coefficient":"0",
                               "coefficient_unit":request["output_unit"],"coefficient_dimension":list(out_dim)})
                continue
            if dim not in coefficients:raise RuntimeError("Ineligible monomial in fitted model")
            name,factor=coefficients[dim]
            # Verify the reconstructed dimensions of every nonzero term.
            combined=tuple(dim[j]+sum(q*d[j] for q,d in zip(p,input_dims)) for j in range(3))
            if combined!=out_dim or c/factor*factor!=c:raise RuntimeError("Dimensional reconstruction failed")
            result.append({"powers":list(p),"coefficient_si":str(c),"coefficient":str(c/factor),
                           "coefficient_unit":name,"coefficient_dimension":list(dim)})
        return result
    if ranked:
        best=ranked[0]
        val_error,train_error=metrics[best]
        test_error=mse(best,test)
        errors={"train":train_error,"validation":val_error,"test":test_error}
        supported=all(e<=tolerance_si*tolerance_si for e in errors.values())
        ties=sum(metrics[m][0]==val_error for m in ranked[1:])
        status="candidate_supported_on_supplied_data" if supported else "candidate_not_supported"
        if supported and ties:status="ambiguous_candidates"
        report.update(status=status,selected_model=encode_model(best),dimension_checked=True,
                      within_preregistered_rmse_tolerance=supported,
                      mse_si_squared={k:str(v) for k,v in errors.items()},
                      mse_output_unit_squared={k:str(v/(out_factor*out_factor)) for k,v in errors.items()},
                      tolerance_si=str(tolerance_si),equal_validation_alternatives=ties,
                      test_predictions=[{"x":[str(v/f) for v,(f,_) in zip(x,input_specs)],
                                         "observed":str(y/out_factor),"predicted":str(predict(best,x)/out_factor),
                                         "residual":str((y-predict(best,x))/out_factor),
                                         "output_unit":request["output_unit"]} for x,y in test])
        if len(ranked)>1:
            alternative=ranked[1]
            report["alternative"]={"model":encode_model(alternative),"validation_mse_si_squared":str(metrics[alternative][0])}
            point=next_measurement(best,alternative,normalized) if multivariate else discriminating_point(best,alternative,train+validation)
            if point is not None:
                x=tuple(Fraction(v) for v in point["x"])
                report["proposed_experiment"]={"x":[str(v/f) for v,(f,_) in zip(x,input_specs)],
                    "input_units":units,"output_unit":request["output_unit"],
                    "selected_prediction":str(Fraction(point["selected_prediction"])/out_factor),
                    "alternative_prediction":str(Fraction(point["alternative_prediction"])/out_factor),
                    "absolute_difference":str(Fraction(point["absolute_difference"])/out_factor),
                    "already_in_test_inputs":x in {q for q,_ in test},
                    "requires_new_measurement":True,"physical_feasibility_verified":False}
    report["sha256"]=digest(report)
    return report

def reproduce(report):
    if not isinstance(report,dict) or not {"request","sha256"}<=report.keys():
        raise ValueError("Invalid report")
    if digest({k:v for k,v in report.items() if k!="sha256"})!=report["sha256"]:
        raise ValueError("Report checksum mismatch")
    other=discover_dimensioned(report["request"])
    return {"matches":other==report,"sha256":other["sha256"],"independent_verification":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    if args.request.stat().st_size>65536:p.error("Input exceeds 64 KiB")
    report=discover_dimensioned(json.loads(args.request.read_text(encoding="utf-8")))
    with args.output.open("x",encoding="utf-8") as f:json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps({"status":report["status"],"search":report["search"],"selected_model":report["selected_model"]},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
