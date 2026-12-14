"""Ideal tubular section and geometrical optics, educational models."""
import math
from .professor_scientific_lab import bounded

def tube(outer,inner,length):
    d,i,l=[bounded(v,positive=True) for v in (outer,inner,length)]
    if i>=d:
        raise ValueError("Bore must be smaller than outside diameter")
    return {"model":"straight_open_tube","unit":"mm","dimensions":list(map(str,(d,i,l))),
            "size":list(map(float,(d,i,l))),"wall_mm":str((d-i)/2),
            "area_pi_factor_mm2":str((d*d-i*i)/4),
            "volume_pi_factor_mm3":str((d*d-i*i)*l/4),
            "surface_pi_factor_mm2":str((d+i)*l+(d*d-i*i)/2),
            "exact_symbolic":True,"print_scale_certified":False,"manufacturing_approved":False}

def optics(n1,n2,incidence):
    a,b=[bounded(v,positive=True) for v in (n1,n2)]
    angle=bounded(incidence)
    if not (1<=a<=10 and 1<=b<=10 and 0<=angle<90):
        raise ValueError("Indices 1 to 10 and incidence 0 to below 90 degrees")
    theta=float(angle)
    s=float(a/b)*math.sin(math.radians(theta))
    critical=math.degrees(math.asin(float(b/a))) if a>b else None
    total=s>1+1e-12
    refraction=None if total else math.degrees(math.asin(min(1.0,s)))
    return {"model":"ideal_planar_interface","n1":str(a),"n2":str(b),
            "incidence_deg":theta,"reflection_deg":theta,"refraction_deg":refraction,
            "critical_deg":critical,"total_internal_reflection":total,
            "critical_tolerance":1e-12,"approximate":True,
            "assumptions":"homogeneous transparent isotropic media; ray optics; no intensity model",
            "physical_experiment":False}
