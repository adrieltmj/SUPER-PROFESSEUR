"""Bounded educational assembly scenes, with two linear keyframes per part."""
import math
from .professor_workspace_3d import solid
from .professor_scientific_lab import bounded

MAX_PARTS=8
FIELDS={"shape","dimensions","position","displacement","rotation"}

def assembly(parts):
    if type(parts) is not list or not 1<=len(parts)<=MAX_PARTS:
        raise ValueError("One to eight parts required")
    items=[]
    radius=0.0
    for index,part in enumerate(parts):
        if type(part) is not dict or set(part)!=FIELDS:
            raise ValueError("Invalid part")
        mesh=solid(part["shape"],part["dimensions"])
        vectors=[]
        for key in ("position","displacement"):
            value=part[key]
            if type(value) is not list or len(value)!=3:
                raise ValueError("Three coordinates required")
            vectors.append([bounded(v) for v in value])
        start,delta=vectors
        end=[a+b for a,b in zip(start,delta)]
        if any(abs(v)>10000 for v in end):
            raise ValueError("End position out of bounds")
        rotation=bounded(part["rotation"])
        if abs(rotation)>360:
            raise ValueError("Rotation limited to one revolution")
        p0,p1=[list(map(float,p)) for p in (start,end)]
        local_radius=max(math.hypot(*v) for v in mesh["vertices"])
        radius=max(radius,local_radius+max(math.hypot(*p0),math.hypot(*p1)))
        items.append({"id":index+1,"mesh":mesh,"start":p0,"end":p1,
                      "start_yaw_deg":0,"end_yaw_deg":float(rotation)})
    return {"parts":items,"unit":"mm","camera_radius":radius,"interpolation":"linear",
            "collision_checked":False,"manufacturing_approved":False,
            "physical_simulation":False}

def frame(scene,t):
    if type(t) not in (float,int) or not 0<=t<=1:
        raise ValueError("Time outside timeline")
    vertices=[];faces=[]
    for part in scene["parts"]:
        offset=len(vertices)
        pos=[(1-t)*a+t*b for a,b in zip(part["start"],part["end"])]
        angle=math.radians(t*part["end_yaw_deg"])
        c,s=math.cos(angle),math.sin(angle)
        vertices.extend([[c*x+s*z+pos[0],y+pos[1],-s*x+c*z+pos[2]]
                         for x,y,z in part["mesh"]["vertices"]])
        faces.extend([[offset+i for i in face] for face in part["mesh"]["faces"]])
    return {"vertices":vertices,"faces":faces}
