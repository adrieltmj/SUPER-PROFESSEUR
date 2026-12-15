"""Bounded scientific instruments with explicit mathematical verification."""
import math
from fractions import Fraction as F
from math import comb
from .cosmos_compute import number
from .sapiens_symbolic import polynomial,evaluate,encode
from .cosmos_laboratory import damped_oscillator
from .science import digest

def seal(data):return data|{"report_sha256":digest(data)}

def taylor(coefficients,center,at,order):
    p=polynomial(coefficients);a,x=map(number,(center,at))
    if type(order) is not int or not 0<=order<=12:raise ValueError("Order must be 0–12")
    shifted=[sum((p[j]*comb(j,k)*a**(j-k) for j in range(k,len(p))),F(0)) for k in range(len(p))]
    low=shifted[:order+1];z=x-a
    approximation=evaluate(low,z);exact=evaluate(p,x)
    remainder=sum((shifted[k]*z**k for k in range(order+1,len(p))),F(0))
    if evaluate(shifted,z)!=exact or exact-approximation!=remainder:
        raise RuntimeError("Taylor identity failed")
    return seal({"center":str(a),"at":str(x),"order":order,"shifted_coefficients":encode(shifted),
                 "truncated_coefficients":encode(low),"approximation":str(approximation),"exact_value":str(exact),
                 "exact_remainder":str(remainder),"identity_verified":True,"scope":"rational_univariate_polynomial"})

def conjugate_gradient(diagonal,off_diagonal,vector,tolerance="1/100000000",max_iterations=512):
    if not isinstance(diagonal,list) or not 2<=len(diagonal)<=4096:raise ValueError("Dimension must be 2–4096")
    n=len(diagonal)
    if not isinstance(off_diagonal,list) or len(off_diagonal)!=n-1 or not isinstance(vector,list) or len(vector)!=n:
        raise ValueError("Invalid tridiagonal dimensions")
    if type(max_iterations) is not int or not 1<=max_iterations<=4096:raise ValueError("Invalid iteration budget")
    from .math_tools import rational
    tol=float(rational(tolerance))
    if not 1e-12<=tol<=1e-3:raise ValueError("Tolerance outside bounds")
    d,e,b=([float(number(v)) for v in row] for row in (diagonal,off_diagonal,vector))
    margin=min(d[i]-(abs(e[i-1]) if i else 0)-(abs(e[i]) if i<n-1 else 0) for i in range(n))
    if margin<=1e-8:raise ValueError("Strictly diagonally dominant symmetric positive definite matrix required")
    def matvec(x):
        return [math.fsum((d[i]*x[i],e[i-1]*x[i-1] if i else 0,e[i]*x[i+1] if i<n-1 else 0)) for i in range(n)]
    def dot(a,b):return math.fsum(x*y for x,y in zip(a,b))
    x=[0.]*n;r=b[:];z=[v/w for v,w in zip(r,d)];p=z[:];rz=dot(r,z)
    scale=max(1.,max(map(abs,b)));iterations=0
    for _ in range(max_iterations):
        if max(map(abs,r))<=tol*scale:break
        ap=matvec(p);den=dot(p,ap)
        if not math.isfinite(den) or den<=0 or not math.isfinite(rz) or rz<=0:raise ValueError("Numerical breakdown")
        alpha=rz/den;x=[a+alpha*v for a,v in zip(x,p)]
        r=[a-alpha*v for a,v in zip(r,ap)]
        z=[v/w for v,w in zip(r,d)];next_rz=dot(r,z);iterations+=1
        if max(map(abs,r))<=tol*scale:break
        p=[a+(next_rz/rz)*v for a,v in zip(z,p)];rz=next_rz
    residual=max(abs(a-v) for a,v in zip(matvec(x),b))
    if not all(math.isfinite(v) for v in x+[residual]):raise ValueError("Nonfinite result")
    return seal({"dimension":n,"solution":x,"iterations":iterations,"relative_residual":residual/scale,
                 "absolute_residual":residual,"converged":residual<=tol*scale,"estimated_forward_error_bound":residual/margin,
                 "bound_includes_roundoff":False,"method":"jacobi_preconditioned_conjugate_gradient",
                 "storage_complexity":"O(n)","work_per_iteration":"O(n)","performance_benchmarked":False,"gpu_used":False})

def mech_thermal(mass,spring,damping,position,velocity,duration,heat_capacity,initial_temperature,steps=256):
    C,T=map(number,(heat_capacity,initial_temperature))
    if C<=0 or T<0:raise ValueError("Positive heat capacity and nonnegative absolute temperature required")
    r=damped_oscillator(mass,spring,damping,position,velocity,duration,steps)
    m,k,x,v=map(number,(mass,spring,position,velocity))
    energy=float((m*v*v+k*x*x)/2)
    rows=[]
    for s in r["samples"]:
        heat=s["dissipated_energy"];temperature=float(T)+heat/float(C)
        rows.append(s|{"temperature_K":temperature,"thermal_energy_gain_J":heat,
                      "total_energy_balance_error_J":abs(s["mechanical_energy"]+heat-energy)})
    final_x,final_v,final_heat=r["final_state"]
    final_energy=float(m)*final_v**2/2+float(k)*final_x**2/2
    return seal({"samples":rows,"final_temperature_K":float(T)+final_heat/float(C),
                 "final_heat_J":final_heat,"final_balance_error_J":abs(final_energy+final_heat-energy),
                 "mechanical_report_sha256":r["report_sha256"],
                 "assumptions":["Linear viscous damping","All dissipated mechanical energy becomes heat","Constant heat capacity","No heat exchange or thermal feedback"],
                 "physical_validation":False,"industrial_safety_certified":False})

def rc_step(resistance,capacitance,source_voltage,initial_voltage,duration,steps=128):
    R,C,U,V,T=map(number,(resistance,capacitance,source_voltage,initial_voltage,duration))
    if R<=0 or C<=0 or T<=0 or type(steps) is not int or not 8<=steps<=512:raise ValueError("Invalid RC parameters")
    r,c,u,v,t=map(float,(R,C,U,V,T));tau=r*c
    rows=[];maximum_error=0.
    for i in range(steps+1):
        s=t*i/steps;factor=math.exp(-s/tau)
        voltage=u+(v-u)*factor;current=(u-v)/r*factor
        capacitor_energy=c*voltage**2/2;initial_energy=c*v*v/2
        # Integrate resistor power and source work analytically, stable for short intervals.
        dissipated=c*(u-v)**2/2*(-math.expm1(-2*s/tau))
        work=u*c*(u-v)*(-math.expm1(-s/tau))
        error=abs(work-(capacitor_energy-initial_energy)-dissipated)
        maximum_error=max(maximum_error,error)
        rows.append({"t":s,"capacitor_voltage_V":voltage,"current_A":current,"stored_energy_J":capacitor_energy,
                     "dissipated_energy_J":dissipated,"source_work_J":work,"energy_balance_error_J":error})
    return seal({"time_constant_s":str(R*C),"samples":rows,"max_energy_balance_error_J":maximum_error,
                 "method":"analytic_ideal_series_RC_constant_source","electrical_safety_certified":False,"physical_validation":False})

def stoichiometry(species):
    """Verify supplied atom-count formulae and calculate limiting reaction extent.
    No reaction discovery, operational chemistry or chemical safety assessment."""
    import re
    if not isinstance(species,list) or not 2<=len(species)<=12:raise ValueError("Expected 2–12 species")
    ids=set();atoms={};parsed=[]
    for row in species:
        if not isinstance(row,dict) or set(row)!={"id","atoms","coefficient","initial_mol"}:raise ValueError("Invalid species")
        ident=row["id"];counts=row["atoms"]
        if not isinstance(ident,str) or not re.fullmatch("[A-Za-z0-9_-]{1,40}",ident) or ident in ids:raise ValueError("Invalid or duplicate species ID")
        ids.add(ident)
        if not isinstance(counts,dict) or not 1<=len(counts)<=16 or any(not isinstance(k,str) or not re.fullmatch("[A-Z][a-z]?",k) or type(v) is not int or not 1<=v<=100 for k,v in counts.items()):
            raise ValueError("Invalid declared atom counts")
        coef,initial=map(number,(row["coefficient"],row["initial_mol"]))
        if not coef or coef.denominator!=1 or abs(coef)>100 or initial<0:raise ValueError("Invalid coefficient or amount")
        for k,v in counts.items():atoms[k]=atoms.get(k,F(0))+coef*v
        parsed.append((ident,coef,initial,counts))
    if not any(c<0 for _,c,_,_ in parsed) or not any(c>0 for _,c,_,_ in parsed):raise ValueError("Reactants and products required")
    balanced=not any(atoms.values())
    data={"balanced":balanced,"atom_residuals":{k:str(v) for k,v in sorted(atoms.items())},
          "extent_mol":None,"limiting_reactants":[],"final_amounts":[],
          "assumptions":["Declared atom counts and signed stoichiometric coefficients","Single ideal reaction proceeding to limiting reactant"],
          "charge_balance_verified":False,"reaction_feasibility_verified":False,"chemical_safety_certified":False}
    if balanced:
        extent=min(n/-c for _,c,n,_ in parsed if c<0)
        final=[(i,c,n,n+c*extent,a) for i,c,n,a in parsed]
        if any(v<0 for _,_,_,v,_ in final):raise RuntimeError("Negative final amount")
        if any(sum(n*a.get(k,0) for _,_,n,_,a in final)!=sum(v*a.get(k,0) for _,_,_,v,a in final) for k in atoms):
            raise RuntimeError("Atom conservation failed")
        data.update(extent_mol=str(extent),limiting_reactants=[i for i,c,n,v,a in final if c<0 and not v],
                    final_amounts=[{"id":i,"initial_mol":str(n),"final_mol":str(v)} for i,c,n,v,a in final])
    return seal(data)
