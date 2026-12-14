"""Small deterministic convex meshes for educational 3D representation.

Coordinates use millimetres (x length, y up, z depth). Curved solids are
polygonal approximations. Not a CAD kernel or manufacturing validation.
"""
import math
from .professor_scientific_lab import bounded

def solid(shape,dimensions):
    sizes={"box":3,"cylinder":2,"sphere":1}
    if type(shape) is not str or shape not in sizes or type(dimensions) is not list or len(dimensions)!=sizes[shape]:
        raise ValueError("Wrong shape or dimension count")
    exact=[bounded(v,positive=True) for v in dimensions]
    d=list(map(float,exact))
    vertices=[]
    faces=[]
    if shape=="box":
        x,z,y=[v/2 for v in d]
        vertices=[[-x,-y,-z],[x,-y,-z],[x,y,-z],[-x,y,-z],
                  [-x,-y,z],[x,-y,z],[x,y,z],[-x,y,z]]
        faces=[[3,2,1,0],[4,5,6,7],[0,1,5,4],[3,7,6,2],[0,4,7,3],[1,2,6,5]]
        volume=str(exact[0]*exact[1]*exact[2])
        volume_pi=None
    elif shape=="cylinder":
        radius,height=d[0]/2,d[1]
        n=32
        for y in (-height/2,height/2):
            vertices.extend([[radius*math.cos(2*math.pi*i/n),y,radius*math.sin(2*math.pi*i/n)] for i in range(n)])
        faces=[list(range(n)),list(range(2*n-1,n-1,-1))]
        faces.extend([[i,i+n,(i+1)%n+n,(i+1)%n] for i in range(n)])
        volume=None
        volume_pi=str(exact[0]**2*exact[1]/4)
    else:
        radius=d[0]/2
        n,rings=24,12
        vertices=[[0,-radius,0]]
        for j in range(1,rings):
            angle=-math.pi/2+math.pi*j/rings
            for i in range(n):
                theta=2*math.pi*i/n
                vertices.append([radius*math.cos(angle)*math.cos(theta),radius*math.sin(angle),radius*math.cos(angle)*math.sin(theta)])
        vertices.append([0,radius,0])
        top=len(vertices)-1
        for i in range(n):
            k=(i+1)%n
            faces.append([0,1+i,1+k])
            for j in range(rings-2):
                a=1+j*n
                faces.append([a+i,a+i+n,a+k+n,a+k])
            a=1+(rings-2)*n
            faces.append([a+i,top,a+k])
        volume=None
        volume_pi=str(exact[0]**3/6)
    return {"shape":shape,"unit":"mm","dimensions":list(map(str,exact)),
            "vertices":vertices,"faces":faces,"volume_exact_mm3":volume,
            "volume_pi_factor_mm3":volume_pi,"mesh_approximate":shape!="box",
            "manufacturing_approved":False}

def projectile(speed,angle,gravity):
    v=bounded(speed,positive=True)
    degrees=bounded(angle)
    g=bounded(gravity,positive=True)
    if not 0<degrees<90:
        raise ValueError("Launch angle must be strictly between 0 and 90 degrees")
    vx=float(v)*math.cos(math.radians(float(degrees)))
    vy=float(v)*math.sin(math.radians(float(degrees)))
    g=float(g)
    duration=2*vy/g
    reach=vx*duration
    peak=vy*vy/(2*g)
    points=[[vx*t,max(0.0,vy*t-g*t*t/2)] for t in (duration*i/100 for i in range(101))]
    points[0]=[0.0,0.0]
    points[-1]=[reach,0.0]
    return {"model":"ideal_ballistic_equal_height","assumptions":"constant gravity, no drag, level launch and landing",
            "duration_s":duration,"range_m":reach,"peak_m":peak,"points":points,
            "approximate":True,"physical_experiment":False}
