"""Parametric rectangular tube, exact geometry, technical views and portable OBJ."""
from fractions import Fraction as F
import math
from .cosmos_compute import number
from .science import digest

def tube(length,width,height,wall,density,frames=24):
    L,W,H,t,rho=map(number,(length,width,height,wall,density))
    if min(L,W,H,t,rho)<=0 or 2*t>=min(L,W):raise ValueError("Positive dimensions and open inner section required")
    if type(frames) is not int or not 2<=frames<=120:raise ValueError("Invalid animation frame count")
    outer=[(F(0),F(0)),(L,F(0)),(L,W),(F(0),W)]
    inner=[(t,t),(L-t,t),(L-t,W-t),(t,W-t)]
    vertices=[(x,y,z) for z in (F(0),H) for ring in (outer,inner) for x,y in ring]
    faces=[]
    def quad(a,b,c,d):faces.extend([(a,b,c),(a,c,d)])
    for i in range(4):
        j=(i+1)%4
        quad(i,j,j+8,i+8)                 # external walls
        quad(i+4,i+12,j+12,j+4)           # cavity walls
        quad(i,i+4,j+4,j)                 # lower annular face
        quad(i+8,j+8,j+12,i+12)           # upper annular face
    area_section=L*W-(L-2*t)*(W-2*t)
    volume=area_section*H
    surface=2*area_section+2*H*(L+W+L-2*t+W-2*t)
    edges={};signed=F(0);mesh_area=F(0)
    for a,b,c in faces:
        for i,j in ((a,b),(b,c),(c,a)):edges.setdefault(tuple(sorted((i,j))),[]).append((i,j))
        A,B,C=(vertices[i] for i in (a,b,c))
        signed+= (A[0]*(B[1]*C[2]-B[2]*C[1])+A[1]*(B[2]*C[0]-B[0]*C[2])+A[2]*(B[0]*C[1]-B[1]*C[0]))/6
        u=[b-a for a,b in zip(A,B)];v=[c-a for a,c in zip(A,C)]
        cross=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
        if sum(z!=0 for z in cross)!=1:raise RuntimeError("Unexpected face orientation")
        mesh_area+=sum(map(abs,cross))/2
    if signed!=volume or mesh_area!=surface or any(len(e)!=2 or e[0]!=e[1][::-1] for e in edges.values()):
        raise RuntimeError("Mesh geometry verification failed")
    scale=F(110)/max(L,W,H)
    def rect(x,y,w,h,dashed=False):
        return f'<rect x="{float(x):.8f}" y="{float(y):.8f}" width="{float(w):.8f}" height="{float(h):.8f}" fill="none" stroke="black"'+(' stroke-dasharray="4 3"' if dashed else '')+'/>'
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 190">']
    for x,name,a,b in ((20,"Front",L,H),(180,"Top",L,W),(340,"Right",W,H)):
        svg.append(f'<text x="{x}" y="17" font-size="11">{name}</text>')
        svg.append(rect(x,30,a*scale,b*scale))
        if name=="Top":svg.append(rect(x+t*scale,30+t*scale,(L-2*t)*scale,(W-2*t)*scale))
        else:
            for offset in (t,a-t):
                X=float(x+offset*scale);Y=float(30+b*scale)
                svg.append(f'<path d="M{X:.8f} 30 V{Y:.8f}" stroke="black" stroke-dasharray="4 3"/>')
        svg.append(f'<text x="{x}" y="157" font-size="9">{float(a):.6g} x {float(b):.6g} mm</text>')
    svg.append(f'<text x="20" y="178" font-size="10">Wall: {float(t):.6g} mm | Shared scale</text></svg>')
    obj=["# SUPER PROFESSEUR rectangular tube; coordinates in mm"]
    obj.extend("v "+" ".join(format(float(c),".15g") for c in v) for v in vertices)
    obj.extend("f "+" ".join(str(i+1) for i in face) for face in faces)
    data={"geometry":"open_rectangular_tube","dimensions_mm":list(map(str,(L,W,H))),"wall_mm":str(t),
          "volume_mm3":str(volume),"surface_mm2":str(surface),"mass_kg":str(rho*volume/10**9),
          "centroid_mm":list(map(str,(L/2,W/2,H/2))),"section_area_mm2":str(area_section),
          "vertices_mm":[list(map(str,v)) for v in vertices],"triangles":[list(v) for v in faces],
          "mesh_volume_verified":True,"mesh_surface_verified":True,"closed_oriented_boundary_verified":True,
          "drawing_svg":"".join(svg),"drawing_dimensions_mm":{"length":str(L),"width":str(W),"height":str(H),"wall":str(t)},
          "obj_text":"\n".join(obj)+"\n","obj_unit":"mm","obj_float_export_exact":False,
          "animation":{"pivot_mm":list(map(str,(L/2,W/2,H/2))),"loop":True,
                       "keyframes":[{"frame":i,"rotation_z_quaternion":[0.,0.,math.sin(math.pi*i/frames),math.cos(math.pi*i/frames)]} for i in range(frames)]},
          "renderer_included":False,"general_cad_kernel":False,"manufacturing_standard_certified":False}
    return data|{"report_sha256":digest(data)}
