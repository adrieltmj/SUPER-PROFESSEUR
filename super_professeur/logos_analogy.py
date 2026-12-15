"""Compare normalized proportional response models under declared scaling."""
from fractions import Fraction as F
from .logos_dimension_plan import bounded
from .science import digest

def compare(source,target,checks,predict):
    # Source and target are declared nonzero reference input/output pairs.
    def anchor(row):
        if not isinstance(row,dict) or set(row)!={"x","y"}:raise ValueError("Expected x and y")
        x,y=map(bounded,(row["x"],row["y"]))
        if not x or not y:raise ValueError("Nonzero reference values required")
        return x,y
    sx,sy=anchor(source);tx,ty=anchor(target)
    if not isinstance(checks,list) or not 1<=len(checks)<=12:raise ValueError("Expected 1–12 comparison pairs")
    seen=set();rows=[]
    for r in checks:
        if not isinstance(r,dict) or set(r)!={"source_x","source_y","target_x","target_y"}:raise ValueError("Invalid comparison")
        a,b,c,d=map(bounded,(r["source_x"],r["source_y"],r["target_x"],r["target_y"]))
        if a==sx or c==tx or (a,c) in seen:raise ValueError("Distinct non-anchor comparison inputs required")
        seen.add((a,c))
        rows.append({"source_x_ratio":str(a/sx),"source_y_ratio":str(b/sy),
                     "target_x_ratio":str(c/tx),"target_y_ratio":str(d/ty),
                     "consistent":a/sx==b/sy==c/tx==d/ty})
    x=bounded(predict);supported=all(r["consistent"] for r in rows)
    data={"checks":rows,"all_checks_consistent":supported,"target_prediction":str(x*ty/tx) if supported else None,
          "scope":"declared_proportional_analogy","empirical_equivalence_verified":False,"generalization_proved":False}
    return data|{"report_sha256":digest(data)}
