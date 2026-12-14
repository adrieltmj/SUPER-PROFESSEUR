"""Bounded educational plotting and Euclidean geometry in a Cartesian plane.

No evaluation of arbitrary expressions. Coordinates and coefficients are exact
rational inputs; graph sampling, lengths and angles use floating point.
"""
from fractions import Fraction
import math
from .professor_workspace_math import number

FAMILIES=("linear","quadratic","cubic","sin","cos","abs","reciprocal")

def coordinate(value):
    x=number(value)
    if abs(x)>10000 or (x and abs(x)<Fraction(1,10**6)):
        raise ValueError("Coordinate magnitude outside supported range")
    return x

def plot(family,a,b,c,xmin,xmax):
    if family not in FAMILIES:
        raise ValueError("Unsupported function")
    a,b,c,lo,hi=map(coordinate,(a,b,c,xmin,xmax))
    if not Fraction(1,1000)<=hi-lo<=20000:
        raise ValueError("Invalid domain")
    a,b,c=map(float,(a,b,c))
    points=[]
    previous=None
    for i in range(401):
        x=float(lo+(hi-lo)*Fraction(i,400))
        if family=="reciprocal" and (x==float(b) or (previous is not None and previous<float(b)<x)):
            points.append(None)
        if family=="linear":y=a*x+b
        elif family=="quadratic":y=a*x*x+b*x+c
        elif family=="cubic":y=a*x**3+b*x+c
        elif family=="sin":y=a*math.sin(b*x)+c
        elif family=="cos":y=a*math.cos(b*x)+c
        elif family=="abs":y=a*abs(x-b)+c
        elif x!=b:y=a/(x-b)+c
        else:y=None
        if y is not None and math.isfinite(y) and abs(y)<=1e12:
            points.append([x,y])
        else:points.append(None)
        previous=x
    finite=[p[1] for p in points if p is not None]
    if not finite:raise ValueError("No plottable values")
    ymin,ymax=min(finite),max(finite)
    if ymin==ymax:
        ymin-=1;ymax+=1
    else:
        margin=(ymax-ymin)*0.05;ymin-=margin;ymax+=margin
    return {"family":family,"coefficients":[a,b,c],"domain":[float(lo),float(hi)],
            "y_range":[ymin,ymax],"points":points,"samples":401,
            "approximate":True,"angle_unit":"radian","certified":False}

def triangle(ax,ay,bx,by,cx,cy):
    A,B,C=[tuple(map(coordinate,p)) for p in ((ax,ay),(bx,by),(cx,cy))]
    cross=(B[0]-A[0])*(C[1]-A[1])-(B[1]-A[1])*(C[0]-A[0])
    if not cross:raise ValueError("Degenerate triangle")
    def squared(p,q):return sum((x-y)**2 for x,y in zip(p,q))
    squares=[squared(B,C),squared(C,A),squared(A,B)]
    lengths=[math.sqrt(float(v)) for v in squares]
    def angle(p,q,r):
        u=[q[i]-p[i] for i in range(2)];v=[r[i]-p[i] for i in range(2)]
        dot=sum(u[i]*v[i] for i in range(2))
        det=abs(u[0]*v[1]-u[1]*v[0])
        return math.degrees(math.atan2(float(det),float(dot)))
    angles=[angle(A,B,C),angle(B,C,A),angle(C,A,B)]
    return {"kind":"triangle","points":[list(map(float,p)) for p in (A,B,C)],
            "squared_lengths":list(map(str,squares)),"lengths":lengths,"angles_deg":angles,
            "area_exact":str(abs(cross)/2),"perimeter":sum(lengths),
            "approximate_lengths_and_angles":True}

def circle(x,y,radius):
    x,y,r=map(coordinate,(x,y,radius))
    if r<=0:raise ValueError("Positive radius required")
    return {"kind":"circle","center":[float(x),float(y)],"radius":float(r),
            "radius_exact":str(r),"area_pi_factor":str(r*r),"circumference_pi_factor":str(2*r),
            "area":math.pi*float(r*r),"circumference":math.pi*float(2*r),"approximate":True}
