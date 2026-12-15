"""Finite candidate thermo-mechanical selection with exact rational arithmetic."""
from .cosmos_compute import number
from .science import digest
from fractions import Fraction as F

def expansion(length_mm,delta_temperature,maximum_expansion_mm,maximum_cost,candidates):
    L,dt,limit,cap=map(number,(length_mm,delta_temperature,maximum_expansion_mm,maximum_cost))
    if L<=0 or limit<0 or cap<0 or not isinstance(candidates,list) or not 1<=len(candidates)<=24:
        raise ValueError("Invalid design bounds")
    rows=[];seen=set()
    for r in candidates:
        if not isinstance(r,dict) or set(r)!={"id","alpha_per_K","cost"} or not isinstance(r["id"],str) or not 1<=len(r["id"])<=60 or r["id"] in seen:
            raise ValueError("Invalid candidate")
        seen.add(r["id"])
        # Coefficients as small as 1e-9; use dedicated bounded rational parser.
        from .math_tools import rational
        alpha=rational(r["alpha_per_K"]);cost=number(r["cost"])
        if abs(alpha)>F(1,100) or alpha.denominator>10**12 or cost<0:raise ValueError("Invalid material")
        strain=alpha*dt
        if abs(strain)>F(1,100):raise ValueError("Small-strain model exceeded")
        change=L*strain
        rows.append({"id":r["id"],"strain":str(strain),"expansion_mm":str(change),"final_length_mm":str(L+change),
                     "cost":str(cost),"feasible":abs(change)<=limit and cost<=cap})
    valid=sorted((r for r in rows if r["feasible"]),key=lambda r:(F(r["cost"]),abs(F(r["expansion_mm"])),r["id"]))
    data={"candidates":rows,"selected":valid[0]["id"] if valid else None,
          "scope":"uniform_temperature_free_linear_thermal_expansion","finite_candidate_optimum":True,
          "stress_modeled":False,"bidirectional_coupling_modeled":False,"physical_validation":False,"industrial_certification":False}
    return data|{"report_sha256":digest(data)}
