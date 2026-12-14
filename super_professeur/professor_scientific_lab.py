"""Initial educational scientific laboratory and technical drawing.

Exact rational calculations in declared idealized SI models. The orthographic
drawing describes a rectangular block, not a manufacturing-approved design.
"""
from fractions import Fraction as F
from .professor_workspace_math import number

def bounded(value, *, positive=False):
    x=number(value)
    if abs(x)>10000 or (x and abs(x)<F(1,1000000)) or (positive and x<=0):
        raise ValueError("Quantity outside supported range")
    return x

def motion(mass,velocity,acceleration,duration):
    m=bounded(mass,positive=True)
    v0=bounded(velocity)
    a=bounded(acceleration)
    t=bounded(duration,positive=True)
    v=v0+a*t
    x=v0*t+a*t*t/2
    initial=m*v0*v0/2
    final=m*v*v/2
    work=m*a*x
    if final-initial!=work:
        raise ArithmeticError("Work-energy identity failed")
    points=[]
    for i in range(101):
        ti=t*F(i,100)
        points.append([float(ti),float(v0*ti+a*ti*ti/2)])
    return {"model":"constant_acceleration_1d","assumptions":"constant mass and net acceleration, initial position zero",
            "mass_kg":str(m),"duration_s":str(t),"displacement_m":str(x),"final_velocity_m_s":str(v),
            "net_force_N":str(m*a),"initial_energy_J":str(initial),"final_energy_J":str(final),"net_work_J":str(work),
            "work_energy_identity":True,"points":points,"exact_results":True,"physical_experiment":False}

def resistor(voltage,resistance,duration):
    v=bounded(voltage)
    r=bounded(resistance,positive=True)
    t=bounded(duration,positive=True)
    i=v/r
    p=v*i
    return {"model":"ideal_dc_resistor","assumptions":"constant voltage and resistance, ideal ohmic resistor",
            "voltage_V":str(v),"resistance_ohm":str(r),"current_A":str(i),
            "power_W":str(p),"energy_J":str(p*t),"duration_s":str(t),
            "exact_results":True,"physical_experiment":False}

def block(length,width,height):
    l,w,h=[bounded(v,positive=True) for v in (length,width,height)]
    return {"model":"rectangular_block","unit":"mm","dimensions":[str(l),str(w),str(h)],
            "views":[{"name":"front","horizontal_mm":str(l),"vertical_mm":str(h),"size":[float(l),float(h)]},
                     {"name":"top","horizontal_mm":str(l),"vertical_mm":str(w),"size":[float(l),float(w)]},
                     {"name":"right","horizontal_mm":str(w),"vertical_mm":str(h),"size":[float(w),float(h)]}],
            "volume_mm3":str(l*w*h),"surface_mm2":str(2*(l*w+l*h+w*h)),
            "projection_layout":"separate labelled orthographic views, shared visual scale",
            "print_scale_certified":False,"manufacturing_approved":False,"exact_dimensions":True}
