"""Deterministic regression suite, not an independent reasoning benchmark."""
import argparse
import json
from fractions import Fraction as F
from .science import digest
from .logos_advanced import inverse,interval,correct,causal_sensitivity

def run():
    records=[]
    def record(family,case,actual,expected):
        records.append({"family":family,"case":case,"passed":actual==expected})
    for i in range(1,21):
        r=inverse("mass_from_energy",{"energy":str(i*18),"velocity":"6"})
        record("inverse_mass",i,r["answer"],str(i))
        r=inverse("series_resistance",{"voltage":str(2*i),"power":str(i),"r1":str(i)})
        record("inverse_resistance",i,r["answer"],str(3*i))
        r=interval("kinetic_energy",{"mass":[str(i),str(i+1)],"velocity":["-2","3"]})
        record("interval",i,[r["minimum"],r["maximum"]],["0",str(F(9*(i+1),2))])
        r=correct("linear_equation",{"a":"2","b":"3","c":str(2*i+3)},{"answer":str(i+1),"unit":"1"})
        record("correction",i,[r["status"],r["verified_answer"]],["corrected",str(i)])
    h=[{"name":"direct","noise":{"U":"1/2"},"equations":{"T":"U","Y":"T"}},
       {"name":"common","noise":{"U":"1/2"},"equations":{"T":"U","Y":"U"}}]
    r=causal_sensitivity(h,"Y","T",{"T":True})
    record("causal",1,r["effect_range"],["0","1"])
    record("causal",2,r["comparison"]["comparisons"][0]["same_observed_pair_distribution"],True)
    record("causal",3,r["selected_hypothesis"],None)
    record("causal",4,r["counterfactual_predictions"][0]["counterfactuals"][0]["probability"],"0")
    record("causal",5,r["counterfactual_predictions"][1]["counterfactuals"][0]["probability"],"1")
    data={"version":"logos-regression-v1","total":len(records),"passed":sum(r["passed"] for r in records),
          "records":records,"independent_benchmark":False,"general_intelligence_certified":False}
    return data|{"report_sha256":digest(data)}

if __name__=="__main__":
    r=run();print(json.dumps(r,indent=2));raise SystemExit(0 if r["passed"]==r["total"] else 1)
