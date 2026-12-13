"""OMEGA exact tool baseline, independent of benchmark answer fields.

A narrow calculator for the six documented question formats. No eval, no
arbitrary execution, no lookup of case IDs, labels or expected answers.
"""
from fractions import Fraction
import re

INT=r"([0-9]{1,8})"
RAT=r"([0-9]{1,8}(?:/[0-9]{1,8}|\.[0-9]{1,8})?)"
SUFFIX=r"(?: Réponds uniquement par la valeur exacte avec son unité si nécessaire\.| Reply only with the exact value and its unit if required\.)?"
PATTERNS=[
    ("linear_equation",r"(?:Trouve x tel que |Find x such that )"+INT+r"x - "+INT+r" = (-?[0-9]{1,9})\."),
    ("mean",r"(?:Quelle est la moyenne arithmétique de |What is the arithmetic mean of )"+INT+r", "+INT+r", "+INT+r", "+INT+r"\s*[?.]"),
    ("fraction_addition",r"(?:Donne la somme exacte de |Give the exact sum of )"+RAT+r"(?: et | and )"+RAT+r"\."),
    ("kinetic_energy",r"Une masse de "+INT+r" kg se déplace à "+RAT+r" m/s\. Calcule son énergie cinétique\."),
    ("kinetic_energy",r"A mass of "+INT+r" kg moves at "+RAT+r" m/s\. Calculate its kinetic energy\."),
    ("rectangle_area",r"Un rectangle mesure "+INT+r" m par "+INT+r" m\. Calcule son aire\."),
    ("rectangle_area",r"A rectangle measures "+INT+r" m by "+INT+r" m\. Calculate its area\."),
    ("ohm_law",r"Une résistance de "+INT+r" ohms est traversée par "+INT+r" A\. Calcule la tension\."),
    ("ohm_law",r"A "+INT+r" ohm resistor carries "+INT+r" A\. Calculate the voltage\."),
]

def solve(prompt):
    if type(prompt) is not str or len(prompt)>1024:
        return {"status":"unsupported","answer":None}
    for domain,pattern in PATTERNS:
        m=re.fullmatch(pattern+SUFFIX,prompt)
        if not m:
            continue
        try:
            p=[Fraction(v) for v in m.groups()]
            if domain=="linear_equation":
                a,b,c=p
                answer=(c+b)/a
                trace=[f"{a}x = {c} + {b}",f"x = {c+b}/{a}"]
                unit=""
            elif domain=="mean":
                answer=sum(p)/len(p)
                trace=[f"sum = {sum(p)}",f"mean = {sum(p)}/{len(p)}"]
                unit=""
            elif domain=="fraction_addition":
                a,b=p
                num=a.numerator*b.denominator+b.numerator*a.denominator
                den=a.denominator*b.denominator
                answer=Fraction(num,den)
                trace=[f"{a} + {b} = {num}/{den}"]
                unit=""
            elif domain=="kinetic_energy":
                m,v=p
                answer=m*v*v/2
                trace=[f"E = {m} * ({v})^2 / 2"]
                unit=" J"
            else:
                answer=p[0]*p[1]
                trace=[f"{p[0]} * {p[1]} = {answer}"]
                unit=" m²" if domain=="rectangle_area" else " V"
            return {"status":"solved","domain":domain,"answer":str(answer)+unit,
                    "trace":trace,"method":"deterministic_exact_arithmetic"}
        except (ZeroDivisionError,ValueError):
            return {"status":"invalid","answer":None}
    return {"status":"unsupported","answer":None}
