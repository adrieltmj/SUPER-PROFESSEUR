"""Deterministic exact arithmetic; never evaluates executable expressions."""
from fractions import Fraction
import re

NUMBER=re.compile(r"[+-]?(?:[0-9]{1,30}(?:\.[0-9]{1,20})?|[0-9]{1,30}/[0-9]{1,30})\Z")

def rational(value):
    if not isinstance(value,str) or not NUMBER.fullmatch(value):
        raise ValueError("Use a bounded integer, decimal or fraction")
    try:
        return Fraction(value)
    except ZeroDivisionError as exc:
        raise ValueError("Zero denominator") from exc

def solve_linear(a,b,c):
    a,b,c=map(rational,(a,b,c))
    if a==0:
        return {"kind":"infinite" if b==c else "none","method":"coefficient nul","verified":True}
    x=(c-b)/a
    return {"kind":"unique","solution":str(x),"steps":[f"{a}x = {c-b}",f"x = {x}"],"verified":a*x+b==c}

def arithmetic(operation,a,b):
    a,b=map(rational,(a,b))
    if operation=="add": value=a+b
    elif operation=="subtract": value=a-b
    elif operation=="multiply": value=a*b
    elif operation=="divide":
        if b==0: raise ValueError("Division by zero")
        value=a/b
    else: raise ValueError("Unsupported operation")
    return {"result":str(value),"method":"exact_rational_arithmetic"}
