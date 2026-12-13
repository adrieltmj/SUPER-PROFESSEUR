"""OMEGA composed reasoning: explicit acyclic calculation programs.

Inputs are typed quantities in SI units. Every step is checked for dimensional
consistency. No arbitrary code, implicit physical assumptions or neural proof.
"""
from fractions import Fraction
import re
from .logos_omega_reasoning import rational
from .logos_omega_knowledge import digest

# Dimensions are (mass, length, time, electric current).
UNITS={"1":(0,0,0,0),"kg":(1,0,0,0),"m":(0,1,0,0),
       "s":(0,0,1,0),"A":(0,0,0,1),"m/s":(0,1,-1,0),
       "m²":(0,2,0,0),"J":(1,2,-2,0),"V":(1,2,-3,-1),
       "Ω":(1,2,-3,-2),"W":(1,2,-3,0)}
MAX_STEPS=16
MAX_INPUTS=16

def name(value):
    if type(value) is not str or not re.fullmatch(r"[a-z][a-z0-9_]{0,31}",value):
        raise ValueError("Invalid variable name")
    return value

def bounded(value,dim):
    if abs(value.numerator)>10**48 or value.denominator>10**48 or any(abs(d)>12 for d in dim):
        raise ValueError("Intermediate magnitude/dimension limit")
    return value,dim

def calculate(inputs,steps,output):
    if type(inputs) is not dict or not 1<=len(inputs)<=MAX_INPUTS or type(steps) is not list or not 1<=len(steps)<=MAX_STEPS:
        raise ValueError("Invalid calculation program size")
    env={}
    for k,q in inputs.items():
        name(k)
        if type(q) is not dict or set(q)!={"value","unit"} or q["unit"] not in UNITS:
            raise ValueError("Unknown unit or quantity")
        env[k]=bounded(rational(q["value"]),UNITS[q["unit"]])
    trace=[]
    for s in steps:
        if type(s) is not dict or set(s)!={"id","op","args"}:
            raise ValueError("Invalid step schema")
        k=name(s["id"]);op=s["op"];args=s["args"]
        if k in env or type(args) is not list or not 1<=len(args)<=16 or any(name(x) not in env for x in args):
            raise ValueError("Duplicate, forward or unknown reference")
        values=[env[x] for x in args]
        if op in ("add","sub","mean"):
            if (op=="sub" and len(values)!=2) or (op=="add" and len(values)<2):
                raise ValueError("Invalid operation arity")
            dim=values[0][1]
            if any(d!=dim for _,d in values):
                raise ValueError("Dimensional mismatch")
            if op=="sub":
                result=values[0][0]-values[1][0]
            else:
                result=sum(v for v,_ in values)
                if op=="mean":
                    result/=len(values)
        elif op in ("mul","div") and len(values)==2:
            (a,da),(b,db)=values
            if op=="mul":
                result=a*b;dim=tuple(x+y for x,y in zip(da,db))
            else:
                if not b:
                    raise ValueError("Division by zero")
                result=a/b;dim=tuple(x-y for x,y in zip(da,db))
        elif op=="square" and len(values)==1:
            a,da=values[0]
            result=a*a;dim=tuple(2*x for x in da)
        else:
            raise ValueError("Unsupported operation or arity")
        env[k]=bounded(result,dim)
        trace.append({"id":k,"op":op,"args":args[:],"value":str(result),"dimension":list(dim)})
    if name(output) not in env or output not in {s["id"] for s in steps}:
        raise ValueError("Output must be a computed step")
    value,dimension=env[output]
    unit=next((u for u,d in UNITS.items() if d==dimension),None)
    proof={"program_sha256":digest({"inputs":inputs,"steps":steps,"output":output}),
           "trace":trace,"output":output,"value":str(value),"unit":unit,"dimension":list(dimension),
           "mode":"symbolic_reference","neural_used":False,
           "scope":"dimensionally checked exact arithmetic; physical premises not certified"}
    return proof

def verify(inputs,steps,output,proof):
    try:
        return type(proof) is dict and calculate(inputs,steps,output)==proof
    except (ValueError,TypeError,KeyError,ZeroDivisionError,OverflowError):
        return False
