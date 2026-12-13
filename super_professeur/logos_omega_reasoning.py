"""Bounded structured mathematical reasoning with exact step verification.

No arbitrary code execution; accepts a typed domain and rational operands.
This is a tool, not an assessment of neural reasoning.
"""
from fractions import Fraction as F
import re
from .logos_omega_foundation import DOMAINS

UNITS={"kinetic_energy":" J","rectangle_area":" m²","ohm_law":" V"}
MAX=10**12

def rational(value):
    if type(value) not in (str,int) or not re.fullmatch(r"[+-]?[0-9]{1,12}(?:/[0-9]{1,12}|\.[0-9]{1,12})?",str(value)):
        raise ValueError("Invalid rational operand")
    x=F(value)
    if abs(x.numerator)>MAX or x.denominator>MAX:
        raise ValueError("Operand out of bounds")
    return x

def operation(op,args):
    if op=="sum":return sum(args,F(0))
    if op=="sub" and len(args)==2:return args[0]-args[1]
    if op=="mul" and len(args)==2:return args[0]*args[1]
    if op=="div" and len(args)==2:return args[0]/args[1]
    raise ValueError("Unsupported operation")

def solve(domain,operands):
    if domain not in DOMAINS or type(operands) is not list or not 2<=len(operands)<=16:
        raise ValueError("Invalid structured problem")
    p=list(map(rational,operands));steps=[]
    if domain=="linear_equation" and len(p)!=3:
        raise ValueError("Expected a,b,c for ax+b=c")
    if domain not in ("linear_equation","mean") and len(p)!=2:
        raise ValueError("Expected two operands")
    if domain in ("kinetic_energy","rectangle_area","ohm_law") and any(x<=0 for x in p):
        raise ValueError("This scoped tool requires positive physical operands")
    def step(op,args):
        result=operation(op,args)
        if abs(result.numerator)>10**48 or result.denominator>10**48:
            raise ValueError("Intermediate value out of bounds")
        steps.append({"operation":op,"operands":list(map(str,args)),"result":str(result)})
        return result
    if domain=="linear_equation":
        result=step("div",[step("sub",[p[2],p[1]]),p[0]])
    elif domain=="mean":
        result=step("div",[step("sum",p),F(len(p))])
    elif domain=="fraction_addition":
        result=step("sum",p)
    elif domain=="kinetic_energy":
        squared=step("mul",[p[1],p[1]])
        result=step("div",[step("mul",[p[0],squared]),F(2)])
    else:
        result=step("mul",p)
    return {"domain":domain,"operands":list(map(str,p)),"steps":steps,
            "answer":str(result)+UNITS.get(domain,""),"mode":"symbolic_reference"}

def verify(domain,operands,proof):
    """Certify exact canonical derivation; equivalent alternative proofs are not scored."""
    if type(proof) is not dict:
        return False
    try:
        expected=solve(domain,operands)
        if proof!=expected:
            return False
        for s in proof["steps"]:
            values=[F(v) for v in s["operands"]]
            if operation(s["operation"],values)!=F(s["result"]):
                return False
        return True
    except (ValueError,TypeError,KeyError,ZeroDivisionError):
        return False
