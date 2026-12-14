"""Bounded chemistry reference and formula arithmetic. No reaction prediction."""
from fractions import Fraction as F
from collections import Counter
from math import gcd,lcm
import re
from .professor_scientific_lab import bounded

SYMBOLS="H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og".split()
# Rounded conventional teaching values; not an isotopic mass database.
MASSES=dict(zip(SYMBOLS[:36],"1.008 4.0026 6.94 9.0122 10.81 12.011 14.007 15.999 18.998 20.180 22.990 24.305 26.982 28.085 30.974 32.06 35.45 39.948 39.098 40.078 44.956 47.867 50.942 51.996 54.938 55.845 58.933 58.693 63.546 65.38 69.723 72.630 74.922 78.971 79.904 83.798".split()))
MASSES.update({"Ag":"107.868","I":"126.904","Ba":"137.327","Au":"196.967","Hg":"200.59","Pb":"207.2","U":"238.029","Sn":"118.710","Sr":"87.62","W":"183.84","Pt":"195.084"})
ROWS=[
 ["H"]+[""]*16+["He"],
 ["Li","Be"]+[""]*10+"B C N O F Ne".split(),
 ["Na","Mg"]+[""]*10+"Al Si P S Cl Ar".split(),
 "K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr".split(),
 "Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe".split(),
 ["Cs","Ba",""]+"Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn".split(),
 ["Fr","Ra",""]+"Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og".split(),
 [""]*2+SYMBOLS[56:71]+[""],
 [""]*2+SYMBOLS[88:103]+[""],
]
def reference():
    return {"rows":ROWS,"elements":[{"symbol":s,"atomic_number":i+1,"mass_g_mol":MASSES.get(s)} for i,s in enumerate(SYMBOLS)],
            "mass_coverage":len(MASSES),"mass_approximate":True}

def formula(text):
    if type(text) is not str or not 1<=len(text)<=80:
        raise ValueError("Invalid formula")
    tokens=re.findall(r"[A-Z][a-z]?|[0-9]+|[()]",text)
    if "".join(tokens)!=text:
        raise ValueError("Only neutral formula syntax")
    stack=[Counter()]
    j=0
    def count():
        nonlocal j
        if j<len(tokens) and tokens[j].isdigit():
            t=tokens[j];j+=1
            if len(t)>3 or t.startswith("0") or not 1<=int(t)<=100:
                raise ValueError("Invalid subscript")
            return int(t)
        return 1
    while j<len(tokens):
        token=tokens[j];j+=1
        if token=="(":
            if len(stack)>=5:raise ValueError("Nesting limit")
            stack.append(Counter())
        elif token==")":
            if len(stack)==1 or not stack[-1]:raise ValueError("Unmatched or empty group")
            group=stack.pop();n=count()
            for k,v in group.items():stack[-1][k]+=v*n
        elif token in SYMBOLS:
            stack[-1][token]+=count()
        else:raise ValueError("Unknown element or misplaced coefficient")
        if sum(stack[-1].values())>10000:raise ValueError("Atom count limit")
    if len(stack)!=1 or not stack[0]:raise ValueError("Incomplete formula")
    return dict(sorted(stack[0].items()))

def molar(text):
    atoms=formula(text)
    if any(s not in MASSES for s in atoms):raise ValueError("Reference mass unavailable")
    mass=sum(F(MASSES[s])*n for s,n in atoms.items())
    return {"formula":text,"atoms":atoms,"mass_g_mol":float(mass),"mass_approximate":True}

def solution(text,mass,volume):
    r=molar(text)
    m=bounded(mass,positive=True);v=bounded(volume,positive=True)
    n=float(m)/r["mass_g_mol"]
    return {**r,"mass_g":str(m),"volume_L":str(v),"amount_mol":n,"concentration_mol_L":n/float(v)}

def balance(reactants,products):
    if type(reactants) is not list or type(products) is not list or not reactants or not products or len(reactants)+len(products)>8:
        raise ValueError("Two to eight species required")
    species=reactants+products
    if len(set(species))!=len(species):raise ValueError("Repeated species")
    counts=[formula(s) for s in species]
    elements=sorted(set().union(*(c.keys() for c in counts)))
    n=len(species)
    matrix=[[F(c.get(e,0)*(1 if j<len(reactants) else -1)) for j,c in enumerate(counts)] for e in elements]
    pivots=[];row=0
    for col in range(n):
        pivot=next((k for k in range(row,len(matrix)) if matrix[k][col]),None)
        if pivot is None:continue
        matrix[row],matrix[pivot]=matrix[pivot],matrix[row]
        p=matrix[row][col];matrix[row]=[v/p for v in matrix[row]]
        for k in range(len(matrix)):
            if k!=row:
                q=matrix[k][col]
                matrix[k]=[v-q*w for v,w in zip(matrix[k],matrix[row])]
        pivots.append(col);row+=1
        if row==len(matrix):break
    free=[j for j in range(n) if j not in pivots]
    if len(free)!=1:raise ValueError("No unique one-dimensional balance")
    x=[F(0)]*n;x[free[0]]=F(1)
    for k,p in enumerate(pivots):x[p]=-matrix[k][free[0]]
    if any(v<=0 for v in x):raise ValueError("No strictly positive balance")
    multiple=lcm(*(v.denominator for v in x))
    coeff=[int(v*multiple) for v in x]
    common=gcd(*coeff);coeff=[v//common for v in coeff]
    if max(coeff)>10000:raise ValueError("Coefficient limit")
    left={e:sum(coeff[j]*counts[j].get(e,0) for j in range(len(reactants))) for e in elements}
    right={e:sum(coeff[j]*counts[j].get(e,0) for j in range(len(reactants),n)) for e in elements}
    if left!=right:raise ArithmeticError("Conservation failed")
    return {"reactants":reactants,"products":products,"coefficients":coeff,"atoms_each_side":left,
            "conserved":True,"reaction_feasibility_verified":False}

# Schematic normalized positions, not measured distances or molecular dynamics.
MOLECULES={
 "H2O":([["O",0,0,0],["H",.79,.61,0],["H",-.79,.61,0]],[[0,1,1],[0,2,1]]),
 "CO2":([["C",0,0,0],["O",-1,0,0],["O",1,0,0]],[[0,1,2],[0,2,2]]),
 "CH4":([["C",0,0,0],["H",1,1,1],["H",-1,-1,1],["H",-1,1,-1],["H",1,-1,-1]],[[0,i,1] for i in range(1,5)]),
 "NH3":([["N",0,.35,0],["H",1,-.35,0],["H",-.5,-.35,.866],["H",-.5,-.35,-.866]],[[0,i,1] for i in range(1,4)]),
 "O2":([["O",-.65,0,0],["O",.65,0,0]],[[0,1,2]]),
}
def molecule(name):
    if name not in MOLECULES:raise ValueError("Unknown model")
    atoms,bonds=MOLECULES[name]
    return {"formula":name,"atoms":atoms,"bonds":bonds,"coordinates":"schematic dimensionless","physical_simulation":False}
