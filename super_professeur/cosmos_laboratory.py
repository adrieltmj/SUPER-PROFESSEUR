"""Bounded mechanical, thermal and electrical educational models."""
import math
from fractions import Fraction as F
from .genesis_simulation import bounded,advance
from .cosmos_compute import number
from .science import digest

def damped_oscillator(mass,spring,damping,position,velocity,duration,steps=256):
    if type(steps) is not int or not 16<=steps<=4096:raise ValueError("Invalid step count")
    m=bounded(mass,0.1,100);k=bounded(spring,0.1,100);c=bounded(damping,0,100)
    x=bounded(position,-10,10);v=bounded(velocity,-10,10);T=bounded(duration,0.01,20)
    if T/steps*max(math.sqrt(k/m),c/m)>0.2:raise ValueError("Reduce step size")
    energy=lambda y:0.5*m*y[1]**2+0.5*k*y[0]**2
    initial=energy((x,v))
    # Integrate dissipated energy alongside position and velocity.
    def rhs(y):return (y[1],(-k*y[0]-c*y[1])/m,c*y[1]**2)
    def integrate(n,record):
        y=(x,v,0.);h=T/n;worst=0.;samples=[]
        for i in range(n+1):
            balance=abs(energy(y)+y[2]-initial);worst=max(worst,balance)
            if record and (i%max(1,math.ceil(n/128))==0 or i==n):
                samples.append({"t":i*h,"position":y[0],"velocity":y[1],"mechanical_energy":energy(y),"dissipated_energy":y[2]})
            if i<n:y=advance(y,rhs,h,"rk4")
            if any(not math.isfinite(z) or abs(z)>1e12 for z in y):raise ValueError("Numerical divergence")
        return y,worst,samples
    coarse,e,samples=integrate(steps,True);fine,e2,_=integrate(steps*2,False)
    data={"model":"linear_viscous_damped_oscillator","samples":samples,"final_state":list(fine),
          "max_energy_balance_error":e2,"coarse_energy_balance_error":e,
          "final_state_refinement_difference":[abs(a-b) for a,b in zip(coarse,fine)],
          "energy_balance_relative_error":e2/max(initial,1e-12),"physical_validation":False}
    return data|{"report_sha256":digest(data)}

def thermal(capacity,conductance,initial,ambient,duration,steps=128):
    if type(steps) is not int or not 8<=steps<=512:raise ValueError("Invalid sample count")
    C=bounded(capacity,0.01,10000);G=bounded(conductance,0.01,1000)
    t0=bounded(initial,0,2000);ta=bounded(ambient,0,2000);T=bounded(duration,0.01,1000)
    rows=[]
    for i in range(steps+1):
        t=T*i/steps;temp=ta+(t0-ta)*math.exp(-G*t/C)
        rows.append({"t":t,"temperature_K":temp,"heat_transferred_J":C*(t0-temp)})
    data={"model":"lumped_thermal_relaxation","time_constant_s":C/G,"samples":rows,
          "assumptions":"uniform temperature, constant capacity and conductance, fixed ambient",
          "physical_validation":False}
    return data|{"report_sha256":digest(data)}

def resistor_network(nodes,branches,fixed):
    # Resistive DC network with prescribed voltages; no connection to physical devices.
    if type(nodes) is not int or not 2<=nodes<=12 or not isinstance(branches,list) or not 1<=len(branches)<=32 or not isinstance(fixed,list) or not 1<=len(fixed)<=nodes:
        raise ValueError("Invalid network bounds")
    known={}
    for item in fixed:
        if not isinstance(item,dict) or set(item)!={"node","voltage"}:raise ValueError("Invalid fixed voltage")
        j=item["node"]
        if type(j) is not int or not 0<=j<nodes or j in known:raise ValueError("Invalid fixed node")
        known[j]=number(item["voltage"])
    edges=[];neighbors=[set() for _ in range(nodes)]
    for item in branches:
        if not isinstance(item,dict) or set(item)!={"a","b","resistance"}:raise ValueError("Invalid branch")
        a,b=item["a"],item["b"]
        if any(type(j) is not int or not 0<=j<nodes for j in (a,b)) or a==b:raise ValueError("Invalid endpoints")
        r=number(item["resistance"])
        if r<=0:raise ValueError("Resistance must be positive")
        edges.append((a,b,r));neighbors[a].add(b);neighbors[b].add(a)
    reached=set(known);todo=list(known)
    while todo:
        for j in neighbors[todo.pop()]-reached:reached.add(j);todo.append(j)
    if len(reached)!=nodes:raise ValueError("Every component requires a prescribed voltage")
    free=[j for j in range(nodes) if j not in known];idx={j:i for i,j in enumerate(free)}
    n=len(free);A=[[F(0)]*(n+1) for _ in free]
    for a,b,r in edges:
        g=1/r
        for i,j in ((a,b),(b,a)):
            if i in idx:
                row=A[idx[i]];row[idx[i]]+=g
                if j in idx:row[idx[j]]-=g
                else:row[-1]+=g*known[j]
    for i in range(n):
        p=next((j for j in range(i,n) if A[j][i]),None)
        if p is None:raise ValueError("Singular network")
        A[i],A[p]=A[p],A[i];v=A[i][i];A[i]=[z/v for z in A[i]]
        for j in range(n):
            if j!=i:
                v=A[j][i];A[j]=[x-v*y for x,y in zip(A[j],A[i])]
    volts=known|{j:A[i][-1] for j,i in idx.items()}
    flows=[F(0)]*nodes;rows=[];power=F(0)
    for a,b,r in edges:
        current=(volts[a]-volts[b])/r;p=current**2*r
        flows[a]+=current;flows[b]-=current;power+=p
        rows.append({"a":a,"b":b,"current_A":str(current),"power_W":str(p)})
    supplied=sum(volts[j]*flows[j] for j in known)
    if any(flows[j] for j in free) or supplied!=power:raise RuntimeError("Network conservation failed")
    data={"node_voltages_V":[str(volts[j]) for j in range(nodes)],"branches":rows,
          "total_dissipated_power_W":str(power),"supplied_power_W":str(supplied),
          "kirchhoff_current_verified":True,"power_balance_verified":True,
          "scope":"ideal_resistive_DC_network","electrical_safety_certified":False}
    return data|{"report_sha256":digest(data)}
