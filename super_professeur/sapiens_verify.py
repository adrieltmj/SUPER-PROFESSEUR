"""Independent computational cross-checks for a bounded subset of SAPIENS tools.

Uses integer cross multiplication rather than the primary Fraction arithmetic.
This is implementation diversity, not independent scientific peer review.
"""
import re
from math import gcd

class VerificationError(ValueError):
    pass

def pair(text,max_length=160):
    if not isinstance(text,str) or len(text)>max_length or not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+|/[0-9]+)?",text):
        raise VerificationError("Invalid rational")
    if "/" in text:
        a,b=map(int,text.split("/"))
    elif "." in text:
        whole,frac=text.split(".")
        a=int(whole+frac);b=10**len(frac)
    else:
        a,b=int(text),1
    if b==0:raise VerificationError("Zero denominator")
    g=gcd(a,b)
    return a//g,b//g

def equal(a,b):
    return a[0]*b[1]==b[0]*a[1]

def add(a,b):
    return a[0]*b[1]+b[0]*a[1],a[1]*b[1]

def neg(a):return -a[0],a[1]
def mul(a,b):return a[0]*b[0],a[1]*b[1]
def zero(a):return a[0]==0

def logic_check(inputs,output):
    names=set();nodes=0
    def walk(expr,depth=0):
        nonlocal nodes
        nodes+=1
        if nodes>128 or depth>12:raise VerificationError("Logic bound")
        if isinstance(expr,str):
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,15}",expr):raise VerificationError("Invalid variable")
            names.add(expr);return
        if not isinstance(expr,list) or not expr or expr[0] not in ("not","and","or","implies","iff") or len(expr)!=(2 if expr[0]=="not" else 3):
            raise VerificationError("Invalid expression")
        for child in expr[1:]:walk(child,depth+1)
    premises=inputs["premises"];conclusion=inputs["conclusion"]
    if not isinstance(premises,list) or len(premises)>12:raise VerificationError("Premise bound")
    for expr in premises+[conclusion]:walk(expr)
    if len(names)>8:raise VerificationError("Variable bound")
    names=sorted(names);n=2**len(names);mask=(1<<n)-1
    variables={name:sum(1<<i for i in range(n) if (i>>(len(names)-1-j))&1) for j,name in enumerate(names)}
    def evaluate(expr):
        if isinstance(expr,str):return variables[expr]
        op,*args=expr;a=evaluate(args[0])
        if op=="not":return mask^a
        b=evaluate(args[1])
        return {"and":a&b,"or":a|b,"implies":(mask^a)|b,"iff":mask^(a^b)}[op]
    allowed=mask
    for p in premises:allowed &= evaluate(p)
    counter=allowed & (mask^evaluate(conclusion))
    if (any(type(output[k]) is not bool for k in ("entailed","premises_satisfiable"))
            or any(type(output[k]) is not int for k in ("satisfying_assignments","assignments_checked"))):
        return False
    if output["entailed"] != (counter==0) or output["premises_satisfiable"] != bool(allowed) or output["satisfying_assignments"]!=allowed.bit_count() or output["assignments_checked"]!=n:
        return False
    witness=output["counterexample"]
    if not counter:return witness is None
    if not isinstance(witness,dict) or set(witness)!=set(names) or any(type(x) is not bool for x in witness.values()):return False
    index=sum(int(witness[name])<<(len(names)-1-j) for j,name in enumerate(names))
    return bool(counter & (1<<index))

def stats_check(inputs,output):
    from functools import cmp_to_key
    values=inputs["values"]
    if not isinstance(values,list) or not 1<=len(values)<=100:raise VerificationError("Statistics bound")
    nums=[pair(v) for v in values];n=len(nums)
    def reduced(p):
        g=gcd(*p);return p[0]//g,p[1]//g
    def summation(items):
        s=(0,1)
        for p in items:s=reduced(add(s,p))
        return s
    nums.sort(key=cmp_to_key(lambda a,b:(a[0]*b[1]>b[0]*a[1])-(a[0]*b[1]<b[0]*a[1])))
    mean=reduced(mul(summation(nums),(1,n)))
    median=reduced(mul(add(nums[(n-1)//2],nums[n//2]),(1,2)))
    second=reduced(mul(summation(mul(p,p) for p in nums),(1,n)))
    variance=reduced(add(second,neg(mul(mean,mean))))
    expected={"mean":mean,"median":median,"min":nums[0],"max":nums[-1],"population_variance":variance}
    return type(output["count"]) is int and output["count"]==n and all(equal(pair(output[k],max_length=6000),p) for k,p in expected.items())

def verified(tool,inputs,output):
    """Return verified, mismatch, or not_checked; never approve unsupported claims."""
    if not isinstance(output,dict) or output.get("status") in ("failed","blocked","insufficient_evidence"):
        return {"status":"not_checked","method":"no_successful_result"}
    try:
        if tool=="arithmetic":
            a,b,r=pair(inputs["a"]),pair(inputs["b"]),pair(output["result"])
            op=inputs["operation"]
            if op=="add":ok=equal(r,add(a,b))
            elif op=="subtract":ok=equal(add(r,b),a)
            elif op=="multiply":ok=equal(r,mul(a,b))
            elif op=="divide":ok=not zero(b) and equal(mul(r,b),a)
            else:raise VerificationError("Unsupported operation")
            method="integer_cross_multiplication"
        elif tool=="linear":
            a,b,c=map(pair,(inputs["a"],inputs["b"],inputs["c"]))
            if zero(a):ok=output["kind"]==("infinite" if equal(b,c) else "none")
            else:ok=output["kind"]=="unique" and equal(add(mul(a,pair(output["solution"])),b),c)
            method="equation_substitution"
        elif tool=="linear_system":
            a,b,c,d,e,f=map(pair,(inputs[k] for k in "abcdef"))
            det=add(mul(a,e),neg(mul(b,d)))
            if not zero(det):
                x,y=pair(output["x"]),pair(output["y"])
                ok=output["kind"]=="unique" and equal(add(mul(a,x),mul(b,y)),c) and equal(add(mul(d,x),mul(e,y)),f)
            else:
                inconsistent=(zero(a) and zero(b) and not zero(c)) or (zero(d) and zero(e) and not zero(f)) or not equal(mul(a,f),mul(c,d)) or not equal(mul(b,f),mul(c,e))
                ok=output["kind"]==("none" if inconsistent else "infinite")
            method="two_equation_substitution_and_rank"
        elif tool=="statistics":
            ok=stats_check(inputs,output)
            method="integer_moments_and_order_statistics"
        elif tool=="logic":
            ok=logic_check(inputs,output)
            method="bitset_truth_table_cross_check"
        elif tool=="science":
            p=inputs["protocol"];v={k:pair(x) for k,x in inputs["inputs"].items()}
            result=output["results"]
            if p=="constant-acceleration-v1":
                t,a,u=v["seconds"],v["acceleration"],v["velocity"]
                ok=equal(pair(result["final_velocity_m_s"]),add(u,mul(a,t))) and equal(mul(pair(result["displacement_m"]),(2,1)),add(mul((2,1),mul(u,t)),mul(a,mul(t,t))))
            elif p=="kinetic-energy-v1":
                ok=equal(mul(pair(result["energy_J"]),(2,1)),mul(v["mass"],mul(v["velocity"],v["velocity"])))
            elif p=="ohm-law-v1":
                ok=equal(pair(result["voltage_V"]),mul(v["current"],v["resistance"])) and equal(pair(result["power_W"]),mul(pair(result["voltage_V"]),v["current"]))
            elif p=="pendulum-small-angle-squared-v1":
                ok=equal(mul(pair(result["period_squared_over_4pi_squared_s2"]),v["gravity"]),v["length"])
            else:return {"status":"not_checked","method":"unsupported_protocol"}
            method="physical_model_identity"
        else:return {"status":"not_checked","method":"no_independent_checker"}
    except (KeyError,TypeError,ValueError,OverflowError):
        return {"status":"mismatch","method":"invalid_result_or_inputs"}
    return {"status":"verified" if ok else "mismatch","method":method,
            "scope":"computational_identity_only","scientific_peer_review":False}
