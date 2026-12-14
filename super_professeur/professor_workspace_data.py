"""Bounded two-column scientific data analysis; exact rational intermediate arithmetic."""
from fractions import Fraction as F
from math import sqrt,comb
from statistics import median
import csv
import io
import re

from .professor_workspace_math import number

MAX_ROWS=200
def scalar(value):
    if type(value) is not str or len(value)>80:raise ValueError("Invalid numeric cell")
    x=number(value)
    if abs(x)>10**9 or (x and abs(x)<F(1,10**9)):
        raise ValueError("Numeric cell outside range")
    # Decimal and fraction denominator bound keeps aggregate rational arithmetic bounded.
    if x.denominator>10**9:raise ValueError("Cell precision limit")
    return x

def validated(rows):
    if type(rows) is not list or not 1<=len(rows)<=MAX_ROWS:raise ValueError("Invalid row count")
    result=[]
    for row in rows:
        if type(row) is not list or len(row)!=2:raise ValueError("Two cells per row required")
        x=scalar(row[0])
        # Optional bounded formula referencing the X cell on the same row.
        y=row[1]
        if type(y) is not str or len(y)>80:raise ValueError("Invalid Y")
        if y.startswith("="):
            match=re.fullmatch(r"=X([+\-*/])([0-9]{1,10}(?:\.[0-9]{1,9})?)",y)
            if not match:raise ValueError("Unsupported formula")
            op,raw=match.groups();b=scalar(raw)
            if op=="+":y=x+b
            elif op=="-":y=x-b
            elif op=="*":y=x*b
            else:
                if not b:raise ValueError("Division by zero")
                y=x/b
            if abs(y)>10**9 or (y and abs(y)<F(1,10**9)) or y.denominator>10**9:
                raise ValueError("Formula result outside range")
        else:y=scalar(y)
        result.append((x,y))
    return result

def summary(values):
    n=len(values);m=sum(values)/n
    ss=sum((v-m)**2 for v in values)
    variance=ss/(n-1) if n>1 else None
    return {"count":n,"sum":float(sum(values)),"mean":float(m),"median":float(median(values)),
            "min":float(min(values)),"max":float(max(values)),
            "sample_variance":None if variance is None else float(variance),
            "sample_sd":None if variance is None else sqrt(float(variance)),
            "type_a_standard_uncertainty":None if variance is None else sqrt(float(variance/n))}

def analyze(rows):
    data=validated(rows);xs,ys=zip(*data);n=len(data)
    mx,my=sum(xs)/n,sum(ys)/n
    sxx=sum((x-mx)**2 for x in xs);syy=sum((y-my)**2 for y in ys)
    sxy=sum((x-mx)*(y-my) for x,y in data)
    regression=None
    if sxx:
        a=sxy/sxx;b=my-a*mx
        r2=sxy*sxy/(sxx*syy) if syy else None
        regression={"slope":float(a),"intercept":float(b),
                    "correlation":None if r2 is None else (1 if sxy>=0 else -1)*sqrt(float(r2)),
                    "r_squared":None if r2 is None else float(r2),
                    "line":[[float(v),float(a*v+b)] for v in (min(xs),max(xs))]}
    lo,hi=min(ys),max(ys)
    bins=[]
    if lo==hi:bins=[{"low":float(lo),"high":float(hi),"count":n}]
    else:
        count=min(10,n);width=(hi-lo)/count;freq=[0]*count
        for y in ys:freq[min(count-1,int((y-lo)/width))]+=1
        bins=[{"low":float(lo+i*width),"high":float(lo+(i+1)*width),"count":v} for i,v in enumerate(freq)]
    return {"points":[[float(x),float(y)] for x,y in data],"x":summary(xs),"y":summary(ys),
            "regression":regression,"histogram":bins,"approximate_display":True,
            "uncertainty_assumption":"independent repeated observations; type A only",
            "causality_verified":False}

def import_csv(text):
    if type(text) is not str or len(text.encode("utf-8"))>65536:raise ValueError("CSV size limit")
    try:
        records=list(csv.reader(io.StringIO(text.removeprefix("\ufeff"),newline=""),strict=True))
    except csv.Error as exc:raise ValueError("Malformed CSV") from exc
    if not records or records[0]!=["X","Y"]:raise ValueError("Expected X,Y header")
    rows=records[1:]
    validated(rows)
    return {"rows":rows}

def binomial(trials,probability):
    if type(trials) is not int or not 1<=trials<=100:raise ValueError("Trial count")
    p=scalar(probability)
    if not 0<=p<=1:raise ValueError("Probability outside [0,1]")
    values=[F(comb(trials,k))*p**k*(1-p)**(trials-k) for k in range(trials+1)]
    if sum(values)!=1:raise ArithmeticError("Distribution invariant")
    return {"trials":trials,"probability":str(p),"mean":float(trials*p),
            "variance":float(trials*p*(1-p)),"points":[[k,float(v)] for k,v in enumerate(values)],
            "normalized_exactly":True,"assumptions":"independent Bernoulli trials, constant probability"}
