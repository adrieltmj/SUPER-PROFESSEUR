"""Evaluate explicit mathematical hypotheses against new observations, not new laws."""
from fractions import Fraction as F
from .genesis_discovery import points,number
from .genesis_hypotheses import hypotheses,evaluate
from .science import digest

def challenge(training,validation,independent_test,tolerance="0"):
    # Test values must be distinct from both fitting and selection values.
    report=hypotheses(training,validation,tolerance=tolerance)
    tests=points(independent_test,2)
    seen={F(r["x"]) for r in report["training"]+report["validation"]}
    if seen & {x for x,y in tests}:raise ValueError("Test overlaps fitting or selection data")
    preferred=report["preferred_candidate"];tol=number(tolerance)
    if preferred is None:raise ValueError("No eligible candidate")
    model=next(r for r in report["families"] if r["family"]==preferred)
    c=list(map(F,model["coefficients"]));observations=[]
    for x,y in tests:
        if preferred=="inverse" and not x:raise ValueError("Test outside selected hypothesis domain")
        prediction=evaluate(preferred,c,x)
        residual=y-prediction
        observations.append({"x":str(x),"observed":str(y),"predicted":str(prediction),
                             "residual":str(residual),"exceeds_tolerance":abs(residual)>tol})
    failed=any(r["exceeds_tolerance"] for r in observations)
    data={"selection_sha256":report["report_sha256"],"selected_family":preferred,
          "test_results":observations,"status":"fails_declared_tolerance" if failed else "not_refuted_by_supplied_test",
          "test_excluded_from_fitting_and_selection":True,"test_provenance_independently_verified":False,
          "scientific_theory_validated":False,"original_discovery":False}
    return data|{"report_sha256":digest(data)}
