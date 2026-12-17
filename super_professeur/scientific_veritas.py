"""Structured scientific checks; no claim of universal physical validity."""
from fractions import Fraction
import math
import hashlib
import json

def _number(x,limit=1e12):
    if type(x) not in (int,float) or not math.isfinite(x) or abs(x)>limit:
        raise ValueError("numeric input outside bounds")
    return float(x)

def _dim(v):
    # SI order: length, mass, time, electric current, temperature, amount, luminosity.
    if not isinstance(v,list) or len(v)!=7 or any(type(x) is not int or abs(x)>12 for x in v):
        raise ValueError("invalid dimension vector")
    return tuple(Fraction(x) for x in v)

def dimensional_check(terms,expected):
    """Each additive term is a product of quantities raised to integer powers."""
    target=_dim(expected)
    if not isinstance(terms,list) or not 1<=len(terms)<=32:
        raise ValueError("invalid terms")
    actual=[]
    for term in terms:
        if not isinstance(term,list) or len(term)>16:
            raise ValueError("invalid factors")
        d=[Fraction(0)]*7
        for factor in term:
            if not isinstance(factor,dict) or set(factor)!={"dimension","power"}:
                raise ValueError("invalid factor")
            p=factor["power"]
            if type(p) is not int or abs(p)>8:
                raise ValueError("invalid exponent")
            d=[a+p*b for a,b in zip(d,_dim(factor["dimension"]))]
        actual.append([int(x) for x in d])
    return {"consistent":all(tuple(d)==target for d in actual),"term_dimensions":actual,
            "expected":expected,"physical_law_proven":False}

def conservation_balance(initial,final,inputs,outputs,*,absolute_tolerance=1e-8):
    """Balance one consistently expressed scalar conserved quantity."""
    a,b,i,o=map(_number,(initial,final,inputs,outputs))
    tol=_number(absolute_tolerance)
    if tol<0:
        raise ValueError("negative tolerance")
    residual=b-a-i+o
    return {"balanced":abs(residual)<=tol,"residual":residual,"tolerance":tol,
            "assumption":"all quantities use the same units and system boundary",
            "physical_law_proven":False}

def measurement_consistency(observed,predicted,observed_std,predicted_std,*,sigma_limit=3.0):
    a,b,s,t,k=map(_number,(observed,predicted,observed_std,predicted_std,sigma_limit))
    if min(s,t)<0 or not 0<k<=10 or math.hypot(s,t)==0:
        raise ValueError("invalid standard uncertainty")
    combined=math.hypot(s,t)
    difference=abs(a-b)
    z=difference/combined
    if not math.isfinite(z):
        raise ValueError("nonfinite standardized discrepancy")
    return {"consistent":z<=k,"standardized_discrepancy":z,"combined_std":combined,
            "assumptions":"independent uncertainties; common units; no systematic bias correction",
            "physical_law_proven":False}

def contradiction_check(predictions,*,absolute_tolerance=0.0):
    """Compare predictions only for explicitly identical conditions and quantity."""
    tol=_number(absolute_tolerance)
    if tol<0 or not isinstance(predictions,list) or not 2<=len(predictions)<=100:
        raise ValueError("invalid predictions or tolerance")
    grouped={}
    ids=set()
    for row in predictions:
        if not isinstance(row,dict) or set(row)!={"id","condition","quantity","unit","value"}:
            raise ValueError("invalid prediction")
        for k in ("id","condition","quantity","unit"):
            if not isinstance(row[k],str) or not 1<=len(row[k])<=120:
                raise ValueError("invalid label")
        if row["id"] in ids:
            raise ValueError("duplicate prediction id")
        ids.add(row["id"])
        key=tuple(row[k] for k in ("condition","quantity","unit"))
        grouped.setdefault(key,[]).append((row["id"],_number(row["value"])))
    conflicts=[]
    compared=0
    for rows in grouped.values():
        for i,(a,x) in enumerate(rows):
            for b,y in rows[i+1:]:
                compared+=1
                if abs(x-y)>tol:
                    conflicts.append({"left":a,"right":b,"difference":abs(x-y)})
    return {"status":"contradiction_detected" if conflicts else "no_conflict_in_comparable_pairs" if compared else "not_comparable",
            "compared_pairs":compared,"conflicts":conflicts,"physical_law_proven":False}

def replication_check(predictions,observations,*,absolute_tolerance):
    """Check a preregistered prediction set against supplied observations."""
    tol=_number(absolute_tolerance)
    if tol<0 or not isinstance(predictions,list) or not isinstance(observations,list) or not 3<=len(predictions)<=500 or len(predictions)!=len(observations):
        raise ValueError("invalid replication sample")
    p=[_number(x) for x in predictions]
    o=[_number(x) for x in observations]
    residuals=[abs(a-b) for a,b in zip(p,o)]
    raw=json.dumps({"predictions":p,"tolerance":tol},sort_keys=True,separators=(",",":"),allow_nan=False)
    return {"consistent":all(x<=tol for x in residuals),"count":len(p),"max_error":max(residuals),
            "mae":sum(residuals)/len(p),"prediction_sha256":hashlib.sha256(raw.encode()).hexdigest(),
            "independent_replication_verified":False,"preregistration_verified":False,"physical_law_proven":False}
