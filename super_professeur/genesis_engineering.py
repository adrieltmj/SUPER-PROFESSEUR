"""Exact constrained selection of idealized planar insulation candidates."""
from fractions import Fraction as F
from .genesis_discovery import number
from .science import digest

def insulation(area,temperature_difference,max_heat_loss,max_cost,candidates):
    A,dt,limit,cap=map(number,(area,temperature_difference,max_heat_loss,max_cost))
    if A<=0 or dt<0 or limit<0 or cap<0:raise ValueError("Invalid design requirements")
    if not isinstance(candidates,list) or not 1<=len(candidates)<=24:raise ValueError("Expected 1–24 candidates")
    rows=[];seen=set()
    for c in candidates:
        if not isinstance(c,dict) or set(c)!={"id","conductivity","thickness","cost_per_m2"} or not isinstance(c["id"],str) or not 1<=len(c["id"])<=60 or c["id"] in seen:
            raise ValueError("Invalid candidate")
        seen.add(c["id"])
        k,d,price=map(number,(c["conductivity"],c["thickness"],c["cost_per_m2"]))
        if k<=0 or d<=0 or price<0:raise ValueError("Invalid material parameters")
        resistance=d/(k*A)
        heat=dt/resistance;cost=price*A
        if heat*d!=k*A*dt:raise RuntimeError("Heat balance mismatch")
        rows.append({"id":c["id"],"heat_loss_W":str(heat),"thermal_resistance_K_per_W":str(resistance),
                     "cost":str(cost),"feasible":heat<=limit and cost<=cap})
    feasible=[r for r in rows if r["feasible"]]
    feasible.sort(key=lambda r:(F(r["cost"]),F(r["heat_loss_W"]),r["id"]))
    data={"candidates":rows,"selected":feasible[0]["id"] if feasible else None,
          "status":"candidate_selected" if feasible else "no_feasible_candidate",
          "assumptions":["steady one-dimensional conduction","uniform material","no thermal bridges or surface resistance"],
          "units":{"area":"m2","temperature_difference":"K","conductivity":"W/(m*K)","thickness":"m"},
          "finite_candidate_search":True,"material_properties_independently_verified":False,
          "construction_or_safety_certified":False,"physical_validation":False}
    return data|{"report_sha256":digest(data)}
