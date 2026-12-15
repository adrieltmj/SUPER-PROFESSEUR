"""Bounded exact polynomial instruments, reversible kinetics laboratory and stepped prism CAD."""
from fractions import Fraction as F
from math import exp, sin, cos, pi, isfinite
from .cosmos_compute import number
from .science import digest

def seal(data):return data|{"report_sha256":digest(data)}
def polynomial_product(left,right,lower,upper):
    if any(not isinstance(p,list) or not 1<=len(p)<=9 for p in (left,right)):raise ValueError("Expected 1–9 coefficients per polynomial")
    a,b=([number(x) for x in p] for p in (left,right));lo,hi=map(number,(lower,upper))
    if lo>hi:raise ValueError("Ordered integration bounds required")
    c=[F(0)]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):c[i+j]+=x*y
    primitive=[F(0)]+[v/(i+1) for i,v in enumerate(c)]
    derivative=[i*primitive[i] for i in range(1,len(primitive))]
    def val(p,x):
        result=F(0)
        for v in reversed(p):result=result*x+v
        return result
    if derivative!=c or any(val(c,x)!=val(a,x)*val(b,x) for x in (lo,hi,(lo+hi)/2)):raise RuntimeError("Polynomial verification failed")
    return seal({"product_coefficients":list(map(str,c)),"primitive_coefficients":list(map(str,primitive)),
                 "definite_integral":str(val(primitive,hi)-val(primitive,lo)),
                 "bounds":list(map(str,(lo,hi))),"primitive_derivative_verified":True,
                 "product_sample_checks":3,"scope":"exact_rational_polynomials"})

def kinetics(forward,reverse,initial_a,initial_b,duration,steps=128):
    """Closed ideal reversible first-order A <-> B with constant rates."""
    k1,k2,a0,b0,t=map(number,(forward,reverse,initial_a,initial_b,duration))
    if min(k1,k2,a0,b0)<0 or k1+k2<=0 or a0+b0<=0 or t<=0:raise ValueError("Invalid rates, amounts or duration")
    if type(steps) is not int or not 8<=steps<=512:raise ValueError("Expected 8–512 coarse steps")
    if (k1+k2)*t/steps>F(1,2):raise ValueError("Reduce duration or increase steps for stability")
    k,r,a,b,T=map(float,(k1,k2,a0,b0,t));total=a+b;eq=r*total/(k+r)
    def analytic(time):return eq+(a-eq)*exp(-(k+r)*time)
    def integrate(n):
        dt=T/n;v=a;out=[v]
        def f(x):return r*total-(k+r)*x
        for _ in range(n):
            p=f(v);q=f(v+dt*p/2);s=f(v+dt*q/2);u=f(v+dt*s)
            v+=dt*(p+2*q+2*s+u)/6
            if not isfinite(v) or not -1e-10*total<=v<=total*(1+1e-10):raise RuntimeError("Nonphysical numerical state")
            out.append(v)
        return out
    coarse,fine=integrate(steps),integrate(2*steps)
    rows=[];ec=ef=0.
    for i,v in enumerate(coarse):
        time=T*i/steps;exact=analytic(time);w=fine[2*i]
        ec=max(ec,abs(v-exact));ef=max(ef,abs(w-exact))
        rows.append({"time_s":time,"a_mol":w,"b_mol":total-w,"analytic_a_mol":exact,
                     "absolute_error_mol":abs(w-exact)})
    balance=max(abs(r["a_mol"]+r["b_mol"]-total) for r in rows)
    return seal({"samples":rows,"coarse_steps":steps,"fine_steps":2*steps,"coarse_max_error_mol":ec,
                 "fine_max_error_mol":ef,"fine_error_not_larger_with_roundoff":ef<=ec+1e-12*max(1,total),
                 "total_initial_mol":str(a0+b0),"equilibrium_a_mol":str(k2*(a0+b0)/(k1+k2)),
                 "max_amount_balance_error_mol":balance,"conservation_enforced_by_reduction":True,
                 "method":"RK4 step doubling vs analytic solution","physical_validation":False,
                 "reaction_identity_or_feasibility_verified":False,"chemical_safety_certified":False})

def stepped_prism(length,height,step_length,step_height,depth,density,frames=24):
    L,H,A,B,D,rho=map(number,(length,height,step_length,step_height,depth,density))
    if min(L,H,A,B,D,rho)<=0 or A>=L or B>=H:raise ValueError("Strictly interior step and positive dimensions required")
    if type(frames) is not int or not 2<=frames<=120:raise ValueError("Invalid frame count")
    # L profile, bottom full width, upper left leg. All dimensions mm.
    profile=[(F(0),F(0)),(L,F(0)),(L,B),(A,B),(A,H),(F(0),H)]
    vertices=[(x,y,z) for z in (F(0),D) for x,y in profile]
    faces=[]
    for i in range(1,5):faces.extend([(0,i+1,i),(6,6+i,6+i+1)])
    for i in range(6):
        j=(i+1)%6;faces.extend([(i,j,j+6),(i,j+6,i+6)])
    area=L*B+A*(H-B);volume=area*D;surface=2*area+2*(L+H)*D
    edges={};signed=F(0);mesh_area=F(0)
    for face in faces:
        a,b,c=face
        for i,j in ((a,b),(b,c),(c,a)):edges.setdefault(tuple(sorted((i,j))),[]).append((i,j))
        X,Y,Z=(vertices[i] for i in face)
        signed+=(X[0]*(Y[1]*Z[2]-Y[2]*Z[1])+X[1]*(Y[2]*Z[0]-Y[0]*Z[2])+X[2]*(Y[0]*Z[1]-Y[1]*Z[0]))/6
        u=[b-a for a,b in zip(X,Y)];v=[b-a for a,b in zip(X,Z)]
        cross=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
        if sum(bool(k) for k in cross)!=1:raise RuntimeError("Invalid planar face")
        mesh_area+=sum(map(abs,cross))/2
    if signed!=volume or mesh_area!=surface or any(len(e)!=2 or e[0]!=e[1][::-1] for e in edges.values()):raise RuntimeError("Mesh verification failed")
    cx=(L*B*L/2+A*(H-B)*A/2)/area
    cy=(L*B*B/2+A*(H-B)*(H+B)/2)/area
    scale=F(100)/max(L,H,D)
    pts=" ".join(f"{20+float(x*scale):.8f},{135-float(y*scale):.8f}" for x,y in profile)
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 190">'
    svg+=f'<text x="20" y="18">Front</text><polygon points="{pts}" fill="none" stroke="black"/>'
    svg+=f'<text x="160" y="18">Top</text><rect x="160" y="35" width="{float(L*scale):.8f}" height="{float(D*scale):.8f}" fill="none" stroke="black"/>'
    svg+=f'<path d="M{160+float(A*scale):.8f} 35 v{float(D*scale):.8f}" stroke="black"/>'
    svg+=f'<text x="300" y="18">Right</text><rect x="300" y="{135-float(H*scale):.8f}" width="{float(D*scale):.8f}" height="{float(H*scale):.8f}" fill="none" stroke="black"/>'
    svg+=f'<path d="M300 {135-float(B*scale):.8f} h{float(D*scale):.8f}" stroke="black"/>'
    svg+=f'<text x="20" y="160" font-size="10">L={float(L):.6g} H={float(H):.6g} depth={float(D):.6g} mm</text><text x="20" y="175" font-size="10">Step x={float(A):.6g} y={float(B):.6g} mm | shared scale</text></svg>'
    obj=["# Stepped prism; coordinates in mm"]+["v "+" ".join(format(float(x),".15g") for x in p) for p in vertices]+["f "+" ".join(str(i+1) for i in f) for f in faces]
    return seal({"geometry":"stepped_prism","profile_area_mm2":str(area),"volume_mm3":str(volume),"surface_mm2":str(surface),
                 "mass_kg":str(rho*volume/10**9),"centroid_mm":list(map(str,(cx,cy,D/2))),
                 "vertices_mm":[list(map(str,v)) for v in vertices],"triangles":[list(f) for f in faces],
                 "closed_oriented_mesh_verified":True,"mesh_volume_surface_verified":True,"drawing_svg":svg,
                 "obj_text":"\n".join(obj)+"\n","obj_unit":"mm",
                 "animation":{"pivot_mm":list(map(str,(cx,cy,D/2))),"loop":True,
                              "keyframes":[{"frame":i,"rotation_z_quaternion":[0.,0.,sin(pi*i/frames),cos(pi*i/frames)]} for i in range(frames)]},
                 "renderer_included":False,"manufacturing_standard_certified":False,"structural_safety_certified":False})
