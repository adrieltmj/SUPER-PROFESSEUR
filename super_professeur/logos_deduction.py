"""Exact finite forward/backward deduction within explicitly declared physical models."""
from fractions import Fraction as F
from .logos_dimension_plan import bounded
from .science import digest

MODELS={
 "uniform_motion":({"distance_m":"m","speed_m_s":"m/s","duration_s":"s"},[("distance_m","speed_m_s","duration_s")]),
 "ideal_dc_resistor":({"voltage_v":"V","current_a":"A","resistance_ohm":"ohm","power_w":"W","energy_j":"J","duration_s":"s"},
                      [("voltage_v","current_a","resistance_ohm"),("power_w","voltage_v","current_a"),("energy_j","power_w","duration_s")]),
 "solution_molarity":({"amount_mol":"mol","concentration_mol_l":"mol/L","volume_l":"L"},[("amount_mol","concentration_mol_l","volume_l")])
}
VERSION="logos-deduction-v1"

def deduce(model,facts,goal):
    if not isinstance(model,str) or model not in MODELS:raise ValueError("Select a supported physical model")
    units,rules=MODELS[model]
    if not isinstance(goal,str) or goal not in units or not isinstance(facts,dict) or not 1<=len(facts)<=len(units) or not set(facts)<=set(units):
        raise ValueError("Invalid fact or goal schema")
    values={k:bounded(v) for k,v in facts.items()}
    if any(v<=0 for v in values.values()):raise ValueError("This model requires strictly positive magnitudes")
    initial={k:str(v) for k,v in sorted(values.items())};trace=[];contradictions=[]
    for _ in range(len(units)+1):
        changed=False;contradictions=[]
        for c,a,b in rules:
            if all(k in values for k in (c,a,b)):
                if values[c]!=values[a]*values[b]:
                    contradictions.append({"relation":[c,a,b],"given_or_derived":str(values[c]),"product":str(values[a]*values[b])})
                continue
            if a in values and b in values:k,v,used,operation=c,values[a]*values[b],[a,b],"multiply"
            elif c in values and a in values:k,v,used,operation=b,values[c]/values[a],[c,a],"divide"
            elif c in values and b in values:k,v,used,operation=a,values[c]/values[b],[c,b],"divide"
            else:continue
            if max(v.numerator.bit_length(),v.denominator.bit_length())>256:raise ValueError("Deduction exceeds arithmetic budget")
            values[k]=v;changed=True
            trace.append({"derived":k,"value":str(v),"unit":units[k],"from":used,"operation":operation,"relation":[c,a,b]})
        if contradictions or not changed:break
    # Recheck the complete derived state rather than only the final operation.
    checked=sum(all(k in values for k in r) for r in rules)
    status="inconsistent" if contradictions else "verified_within_model" if goal in values and checked else "underdetermined"
    data={"version":VERSION,"model":model,"facts":initial,"goal":goal,"status":status,
          "answer":str(values[goal]) if status=="verified_within_model" else None,"unit":units[goal],
          "trace":trace,"contradictions":contradictions,"checked_relations":checked,
          "undetermined_quantities":sorted(set(units)-set(values)),
          "model_assumptions_declared":True,"empirical_validation":False,"free_form_reasoning":False}
    return data|{"report_sha256":digest(data)}
