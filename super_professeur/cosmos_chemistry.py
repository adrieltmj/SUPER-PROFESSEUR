"""Bounded educational composition and mass-balance calculations."""
from fractions import Fraction as F
import re
from .cosmos_compute import number
from .science import digest

def composition(components):
    if not isinstance(components,list) or not 2<=len(components)<=16:raise ValueError("Expected 2–16 components")
    rows=[];seen=set()
    for c in components:
        if not isinstance(c,dict) or set(c)!={"id","mass_g","molar_mass_g_mol"} or not isinstance(c["id"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}",c["id"]) or c["id"] in seen:
            raise ValueError("Invalid component")
        seen.add(c["id"]);m,M=map(number,(c["mass_g"],c["molar_mass_g_mol"]))
        if m<0 or M<=0:raise ValueError("Invalid mass or molar mass")
        rows.append((c["id"],m,m/M))
    mass=sum(r[1] for r in rows);moles=sum(r[2] for r in rows)
    if mass<=0:raise ValueError("Positive total mass required")
    result=[{"id":i,"mass_g":str(m),"amount_mol":str(n),"mass_fraction":str(m/mass),"mole_fraction":str(n/moles)} for i,m,n in rows]
    if sum(F(r["mass_fraction"]) for r in result)!=1 or sum(F(r["mole_fraction"]) for r in result)!=1:
        raise RuntimeError("Composition conservation failed")
    data={"components":result,"total_mass_g":str(mass),"total_amount_mol":str(moles),
          "fraction_sums_verified":True,"molar_masses_user_supplied":True,"chemical_interactions_modeled":False}
    return data|{"report_sha256":digest(data)}
