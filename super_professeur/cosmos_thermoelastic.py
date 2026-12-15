"""Exact linear axial thermoelastic comparison, ideal rigid restraint."""
from fractions import Fraction as F
from .cosmos_compute import number
from .math_tools import rational
from .science import digest

def compare(length_mm,area_mm2,delta_temperature,max_stress_mpa,max_cost,candidates):
    L,A,dt,cap,cost_cap=map(number,(length_mm,area_mm2,delta_temperature,max_stress_mpa,max_cost))
    if L<=0 or A<=0 or cap<0 or cost_cap<0 or not isinstance(candidates,list) or not 1<=len(candidates)<=24:
        raise ValueError("Invalid thermoelastic constraints")
    rows=[];seen=set()
    for r in candidates:
        if not isinstance(r,dict) or set(r)!={"id","alpha_per_K","young_mpa","cost"} or not isinstance(r["id"],str) or not 1<=len(r["id"])<=40 or r["id"] in seen:
            raise ValueError("Invalid material candidate")
        seen.add(r["id"]);alpha,E,c=map(rational,(r["alpha_per_K"],r["young_mpa"],r["cost"]))
        if abs(alpha)>F(1,100) or not 0<E<=10**7 or not 0<=c<=10**9 or any(v.denominator>10**12 for v in (alpha,E,c)):
            raise ValueError("Material parameter outside bounds")
        thermal=alpha*dt
        if abs(thermal)>F(1,100):raise ValueError("Small-strain model exceeded")
        stress=-E*thermal;force=A*stress;energy=stress**2/(2*E)*A*L/1000
        if stress/E+thermal!=0 or energy<0:raise RuntimeError("Constitutive identity failed")
        rows.append({"id":r["id"],"free_expansion_mm":str(L*thermal),"restrained_stress_mpa":str(stress),
                     "axial_force_N":str(force),"elastic_energy_J":str(energy),"cost":str(c),
                     "feasible":abs(stress)<=cap and c<=cost_cap})
    feasible=sorted((r for r in rows if r["feasible"]),key=lambda r:(F(r["cost"]),abs(F(r["restrained_stress_mpa"])),r["id"]))
    data={"candidates":rows,"selected":feasible[0]["id"] if feasible else None,
          "scope":"uniform_temperature_perfect_axial_restraint_linear_elasticity",
          "constitutive_identity_verified":True,"finite_candidate_optimum":True,"yield_buckling_fatigue_modeled":False,
          "material_properties_verified":False,"industrial_safety_certified":False,"physical_validation":False}
    return data|{"report_sha256":digest(data)}
