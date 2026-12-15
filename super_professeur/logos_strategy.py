"""Typed problem routing, independent exact checks and bounded candidate correction."""
from fractions import Fraction as F
from .logos_dimension_plan import bounded,execute
from .cosmos_compute import system
from .math_tools import rational
from .science import digest

SCHEMAS={
    "travel_time":{"distance_m","speed_m_s"},
    "electrical_energy":{"voltage_v","current_a","duration_s"},
    "solution_concentration":{"amount_mol","volume_l"},
    "linear_pair":{"a","b","c","d","e","f"},
}
# Concentration uses explicit litres, not the four-axis dimension engine.
def solve(inputs,candidate=None):
    if not isinstance(inputs,dict) or len(inputs)>16:
        raise ValueError("Expected bounded input object")
    matches=[k for k,keys in SCHEMAS.items() if set(inputs)==keys]
    if len(matches)!=1:
        result={"status":"abstained","reason":"unsupported_or_ambiguous_input_schema","answer":None,"selected_tool":None}
        return result|{"report_sha256":digest(result)}
    goal=matches[0];v={k:bounded(x) for k,x in inputs.items()}
    if goal=="linear_pair":
        a,b,c,d,e,f=(v[k] for k in ("a","b","c","d","e","f"))
        if any(abs(x)>10000 or x.denominator>10000 for x in (a,b,c,d,e,f)):
            raise ValueError("Linear-system coefficients exceed exact solver bounds")
        det=a*e-b*d
        if not det:
            result={"status":"abstained","reason":"nonunique_or_inconsistent_system","answer":None,"selected_tool":"linear_pair"}
            return result|{"report_sha256":digest(result)}
        direct=[(c*e-b*f)/det,(a*f-c*d)/det]
        cross=system([[str(a),str(b)],[str(d),str(e)]],[str(c),str(f)])
        checked=cross["status"]=="unique" and cross["particular_solution"]==list(map(str,direct)) and a*direct[0]+b*direct[1]==c and d*direct[0]+e*direct[1]==f
        answer={"x":str(direct[0]),"y":str(direct[1])};unit="1";methods=["Cramer","Gauss-Jordan and substitution"]
        trace=cross
    elif goal=="solution_concentration":
        n,l=v["amount_mol"],v["volume_l"]
        if n<0 or l<=0:raise ValueError("Nonnegative solute and positive solution volume required")
        value=n/l;si_value=n/(l/1000)
        checked=value*l==n and si_value/1000==value
        answer={"value":str(value)};unit="mol/L";methods=["molar ratio","SI volume conversion and substitution"]
        trace={"concentration_mol_m3":str(si_value)}
    else:
        if goal=="travel_time":
            d,s=v["distance_m"],v["speed_m_s"]
            if d<0 or s<=0:raise ValueError("Nonnegative distance and positive speed required")
            quantities={"distance":{"value":str(d),"dimension":[0,1,0,0]},"speed":{"value":str(s),"dimension":[0,1,-1,0]}}
            steps=[{"id":"time","operation":"divide","left":"distance","right":"speed"}];output="time"
            value=d/s;unit="s";dim=[0,0,1,0]
            check=value*s==d
        else:
            u,i,t=v["voltage_v"],v["current_a"],v["duration_s"]
            if min(u,i,t)<0:raise ValueError("Nonnegative magnitudes required")
            quantities={"voltage":{"value":str(u),"dimension":[1,2,-3,-1]},"current":{"value":str(i),"dimension":[0,0,0,1]},"duration":{"value":str(t),"dimension":[0,0,1,0]}}
            steps=[{"id":"power","operation":"multiply","left":"voltage","right":"current"},{"id":"energy","operation":"multiply","left":"power","right":"duration"}];output="energy"
            value=u*(i*t);unit="J";dim=[1,2,-2,0];check=value==u*i*t
        trace=execute(quantities,steps,output)
        checked=trace["value"]==str(value) and trace["dimension"]==dim and check
        answer={"value":str(value)};methods=["dimensional calculation graph","direct formula and identity check"]
    if not checked:
        raise RuntimeError("Independent strategy agreement failed")
    critique=None
    if candidate is not None:
        if not isinstance(candidate,dict) or set(candidate)!=set(answer)|{"unit"}:raise ValueError("Candidate keys must match answer plus unit")
        issues=[]
        for k,expected in answer.items():
            try:ok=rational(candidate[k])==rational(expected)
            except ValueError:ok=False
            if not ok:issues.append(k+"_mismatch")
        if candidate["unit"]!=unit:issues.append("unit_mismatch")
        critique={"status":"corrected" if issues else "accepted","issues":issues}
    result={"status":"verified_within_model","goal":goal,"answer":answer,"unit":unit,"selected_tool":goal,
            "selection_method":"exact_input_schema","methods":methods,"strategy_agreement":True,"trace":trace,
            "critique":critique,"empirical_validation":False,"free_form_reasoning":False,"model_weights_updated":False}
    return result|{"report_sha256":digest(result)}

def interval(inputs):
    if not isinstance(inputs,dict) or set(inputs) not in (SCHEMAS["travel_time"],SCHEMAS["electrical_energy"],SCHEMAS["solution_concentration"]):
        raise ValueError("Unsupported interval schema")
    ranges={}
    for k,p in inputs.items():
        if not isinstance(p,list) or len(p)!=2:raise ValueError("Two endpoints required")
        lo,hi=map(bounded,p)
        if lo>hi or lo<0:raise ValueError("Ordered nonnegative interval required")
        ranges[k]=(lo,hi)
    if "speed_m_s" in ranges:
        d,s=ranges["distance_m"],ranges["speed_m_s"]
        if s[0]<=0:raise ValueError("Positive speed required")
        lo,hi=d[0]/s[1],d[1]/s[0];unit="s"
    elif "volume_l" in ranges:
        n,l=ranges["amount_mol"],ranges["volume_l"]
        if l[0]<=0:raise ValueError("Positive volume required")
        lo,hi=n[0]/l[1],n[1]/l[0];unit="mol/L"
    else:
        u,i,t=ranges["voltage_v"],ranges["current_a"],ranges["duration_s"]
        lo,hi=u[0]*i[0]*t[0],u[1]*i[1]*t[1];unit="J"
    result={"minimum":str(lo),"maximum":str(hi),"unit":unit,"kind":"exact_rectangular_input_range","confidence_interval":False,"correlation_modeled":False}
    return result|{"report_sha256":digest(result)}
