"""Local workspace arithmetic and measurement reference. No eval, no execution."""
from fractions import Fraction as F
import re

def number(value):
    if type(value) is not str or len(value)>80:
        raise ValueError("Invalid value")
    s=value.strip().replace(",",".")
    if not re.fullmatch(r"[+-]?[0-9]{1,32}(?:\.[0-9]{1,32}|/[0-9]{1,32})?",s):
        raise ValueError("Use a decimal, integer or exact fraction")
    return bounded(F(s))

def bounded(x):
    if abs(x.numerator)>10**96 or x.denominator>10**96:
        raise ValueError("Magnitude limit")
    return x

# family, scale to reference unit, affine offset to reference unit.
GROUPS={
 "Longueur / Length":{"mm":"1/1000","cm":"1/100","dm":"1/10","m":"1","km":"1000"},
 "Surface / Area":{"mm²":"1/1000000","cm²":"1/10000","dm²":"1/100","m²":"1","ha":"10000","km²":"1000000"},
 "Volume":{"mm³":"1/1000000000","cm³":"1/1000000","dm³":"1/1000","m³":"1","mL":"1/1000000","L":"1/1000"},
 "Masse / Mass":{"mg":"1/1000000","g":"1/1000","kg":"1","t":"1000"},
 "Temps / Time":{"ms":"1/1000","s":"1","min":"60","h":"3600","d":"86400"},
 "Vitesse / Speed":{"m/s":"1","km/h":"5/18"},
 "Pression / Pressure":{"Pa":"1","kPa":"1000","bar":"100000","atm":"101325"},
 "Énergie / Energy":{"J":"1","kJ":"1000","Wh":"3600","kWh":"3600000"},
 "Puissance / Power":{"W":"1","kW":"1000","MW":"1000000"},
 "Courant / Current":{"mA":"1/1000","A":"1","kA":"1000"},
 "Tension / Voltage":{"mV":"1/1000","V":"1","kV":"1000"},
 "Résistance / Resistance":{"Ω":"1","kΩ":"1000","MΩ":"1000000"},
 "Fréquence / Frequency":{"Hz":"1","kHz":"1000","MHz":"1000000","GHz":"1000000000"},
 "Température / Temperature":{"K":"1","°C":"1","°F":"5/9"},
}
TEMPERATURE="Température / Temperature"
OFFSETS={"K":F(0),"°C":F("273.15"),"°F":F("459.67")*F(5,9)}
def reference():
    return [{"family":family,"units":[{"unit":u,"scale":str(F(scale)),
             "offset":str(OFFSETS.get(u,F(0))) if family==TEMPERATURE else "0"}
             for u,scale in units.items()]} for family,units in GROUPS.items()]

def convert(value,source,target):
    family=next((g for g,units in GROUPS.items() if source in units),None)
    if family is None or target not in GROUPS[family]:
        raise ValueError("Incompatible units")
    units=GROUPS[family]
    a,b=F(units[source]),F(units[target])
    c,d=(OFFSETS[source],OFFSETS[target]) if family==TEMPERATURE else (F(0),F(0))
    x=number(value)
    base=bounded(x*a+c)
    if family==TEMPERATURE and base<0:
        raise ValueError("Temperature below absolute zero")
    y=bounded((base-d)/b)
    return {"value":str(y),"unit":target,"family":family,"formula":"(value × scale_source + offset_source − offset_target) / scale_target",
            "scale_source":str(a),"scale_target":str(b),"offset_source":str(c),"offset_target":str(d),"exact":True}

def calculate(left,operation,right="0"):
    a,b=number(left),number(right)
    if operation=="add":v=a+b
    elif operation=="sub":v=a-b
    elif operation=="mul":v=a*b
    elif operation=="div":v=a/b
    elif operation=="pow":
        if b.denominator!=1 or abs(b)>12 or (a==0 and b<=0):
            raise ValueError("Integer exponent -12 to 12; undefined zero power")
        v=a**int(b)
    else:raise ValueError("Unknown operation")
    return {"value":str(bounded(v)),"exact":True,"operation":operation,"operands":[str(a),str(b)]}
