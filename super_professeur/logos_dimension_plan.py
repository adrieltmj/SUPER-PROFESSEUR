"""Exact bounded arithmetic DAG with four SI base dimensions, no expression eval."""
import re
from fractions import Fraction as F
from .math_tools import rational
from .science import digest

def name(value):
    return isinstance(value,str) and re.fullmatch("[a-z][a-z0-9_]{0,23}",value) is not None

def bounded(value):
    q=rational(value)
    if abs(q)>10**9 or q.denominator>10**9:raise ValueError("Input exceeds numeric bounds")
    return q

def dimension(value):
    if not isinstance(value,list) or len(value)!=4 or any(type(x) is not int or abs(x)>12 for x in value):
        raise ValueError("Expected exponents for kg, m, s, A")
    return tuple(value)

def execute(inputs,steps,output):
    if not isinstance(inputs,dict) or not 1<=len(inputs)<=16 or not isinstance(steps,list) or not 1<=len(steps)<=16:
        raise ValueError("Expected 1–16 inputs and 1–16 steps")
    values={};initial={}
    for k,item in inputs.items():
        if not name(k) or not isinstance(item,dict) or set(item)!={"value","dimension"}:raise ValueError("Invalid quantity")
        v,d=bounded(item["value"]),dimension(item["dimension"])
        values[k]=(v,d);initial[k]={"value":str(v),"dimension":list(d)}
    pending={}
    for row in steps:
        if not isinstance(row,dict) or set(row)!={"id","operation","left","right"}:raise ValueError("Invalid step")
        k=row["id"]
        if not name(k) or k in values or k in pending or row["operation"] not in ("add","subtract","multiply","divide") or not all(name(row[x]) for x in ("left","right")):
            raise ValueError("Invalid operation or duplicate identifier")
        pending[k]=row
    if not name(output) or output not in pending:raise ValueError("Output must be a step")
    if any(row[x] not in values and row[x] not in pending for row in steps for x in ("left","right")):
        raise ValueError("Unknown dependency")
    trace=[]
    while pending:
        ready=sorted(k for k,r in pending.items() if r["left"] in values and r["right"] in values)
        if not ready:raise ValueError("Cyclic calculation graph")
        for k in ready:
            r=pending.pop(k);a,da=values[r["left"]];b,db=values[r["right"]];op=r["operation"]
            if op in ("add","subtract"):
                if da!=db:raise ValueError("Incompatible dimensions for addition or subtraction")
                v=a+b if op=="add" else a-b;d=da
            elif op=="multiply":v=a*b;d=tuple(x+y for x,y in zip(da,db))
            else:
                if not b:raise ValueError("Division by zero")
                v=a/b;d=tuple(x-y for x,y in zip(da,db))
            dimension(list(d))
            if max(v.numerator.bit_length(),v.denominator.bit_length())>512:raise ValueError("Intermediate exceeds numeric budget")
            values[k]=(v,d);trace.append(r|{"value":str(v),"dimension":list(d)})
    v,d=values[output]
    data={"inputs":initial,"trace":trace,"output":output,"value":str(v),"dimension":list(d),
          "dimension_basis":["kg","m","s","A"],"dimensional_consistency_checked":True,
          "dependency_order_resolved":True,"physical_assumptions_validated":False,"automatic_problem_understanding":False}
    return data|{"report_sha256":digest(data)}
