"""Parametric rectangular solids, technical views and educational mesh animation."""
import math
from fractions import Fraction as F
from .cosmos_compute import number
from .science import digest

def dimensions(length,width,height):
    v=list(map(number,(length,width,height)))
    if any(x<=0 for x in v):raise ValueError("Positive dimensions required")
    return v

def drawing(length,width,height):
    l,w,h=dimensions(length,width,height)
    views=[("front",l,h),("top",l,w),("right",w,h)]
    # Fixed drawing coordinates, independent scale shared across all views.
    scale=F(120)/max(l,w,h)
    parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 210">']
    for i,(name,x,y) in enumerate(views):
        origin=20+180*i;X=float(x*scale);Y=float(y*scale)
        parts.append(f'<rect x="{origin}" y="35" width="{X:.6f}" height="{Y:.6f}" fill="none" stroke="black"/>')
        parts.append(f'<text x="{origin}" y="20" font-size="12">{name}</text>')
        parts.append(f'<text x="{origin}" y="{45+Y:.6f}" font-size="10">{x} mm × {y} mm</text>')
    parts.append('</svg>')
    data={"unit":"mm","views":[{"name":n,"width":str(x),"height":str(y)} for n,x,y in views],
          "svg":"".join(parts),"shared_scale_px_per_mm":str(scale),
          "scope":"rectangular_solid_orthographic_views","manufacturing_standard_certified":False}
    return data|{"report_sha256":digest(data)}

def solid(length,width,height,density):
    l,w,h=dimensions(length,width,height);rho=number(density)
    if rho<=0:raise ValueError("Positive density in kg/m3 required")
    volume=l*w*h;area=2*(l*w+l*h+w*h)
    data={"dimensions_mm":list(map(str,(l,w,h))),"volume_mm3":str(volume),"surface_mm2":str(area),
          "mass_kg":str(rho*volume/10**9),"centroid_mm":list(map(str,(l/2,w/2,h/2))),
          "geometry":"rectangular_solid","density_user_supplied":True,"fabrication_certified":False}
    return data|{"report_sha256":digest(data)}

def mesh(length,width,height,frames=24):
    l,w,h=dimensions(length,width,height)
    if type(frames) is not int or not 2<=frames<=120:raise ValueError("Invalid animation frame count")
    vertices=[(0,0,0),(l,0,0),(l,w,0),(0,w,0),(0,0,h),(l,0,h),(l,w,h),(0,w,h)]
    faces=[[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]]
    edges={}
    volume=F(0)
    for a,b,c in faces:
        for i,j in ((a,b),(b,c),(c,a)):
            edge=tuple(sorted((i,j)));edges.setdefault(edge,[]).append((i,j))
        x,y,z=vertices[a];u,v,w0=vertices[b];p,q,r=vertices[c]
        volume+=F(x*(v*r-w0*q)+y*(w0*p-u*r)+z*(u*q-v*p),6)
    if any(len(e)!=2 or e[0]!=e[1][::-1] for e in edges.values()) or volume!=l*w*h:
        raise RuntimeError("Mesh topology or volume check failed")
    keyframes=[]
    for i in range(frames):
        angle=2*math.pi*i/frames
        keyframes.append({"frame":i,"rotation_z_quaternion":[0.,0.,math.sin(angle/2),math.cos(angle/2)]})
    data={"vertices_mm":[list(map(str,v)) for v in vertices],"triangles":faces,"signed_volume_mm3":str(volume),
          "closed_oriented_mesh_verified":True,"animation":{"pivot_mm":list(map(str,(l/2,w/2,h/2))),"keyframes":keyframes,"loop":True},
          "renderer_included":False,"general_cad_kernel":False}
    return data|{"report_sha256":digest(data)}
