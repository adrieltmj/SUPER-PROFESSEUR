"""Bounded ODE laboratory with analytic references and step refinement."""
import math
from .math_tools import rational
from .science import digest

VERSION="genesis-ode-v1"
MODELS=("decay","oscillator","logistic")
METHODS=("euler","rk4")

def bounded(value,low,high):
    x=float(rational(value))
    if not low<=x<=high:
        raise ValueError("Parameter outside numerical bounds")
    return x

def setup(model,rate,initial):
    if model=="decay":
        return (initial,),lambda y:(-rate*y[0],),lambda t:(initial*math.exp(-rate*t),)
    if model=="oscillator":
        return (initial,0.0),lambda y:(y[1],-rate*rate*y[0]),lambda t:(initial*math.cos(rate*t),-initial*rate*math.sin(rate*t))
    if model=="logistic":
        # Normalized population fraction, fixed carrying capacity 1.
        return (initial,),lambda y:(rate*y[0]*(1-y[0]),),lambda t:(1/(1+(1/initial-1)*math.exp(-rate*t)),)
    raise ValueError("Unknown model")

def shift(y,k,h):
    return tuple(v+h*d for v,d in zip(y,k))

def advance(y,f,h,method):
    k1=f(y)
    if method=="euler":
        return shift(y,k1,h)
    k2=f(shift(y,k1,h/2))
    k3=f(shift(y,k2,h/2))
    k4=f(shift(y,k3,h))
    return tuple(v+h*(a+2*b+2*c+d)/6 for v,a,b,c,d in zip(y,k1,k2,k3,k4))

def integrate(model,rate,initial,duration,steps,method,record=False):
    y,f,exact=setup(model,rate,initial)
    h=duration/steps
    samples=[]
    max_error=0.0
    invariant_error=0.0
    initial_energy=0.5*rate*rate*initial*initial
    stride=max(1,math.ceil(steps/128))
    for i in range(steps+1):
        t=i*h
        reference=exact(t)
        error=max(abs(v-r) for v,r in zip(y,reference))
        max_error=max(max_error,error)
        if model=="oscillator":
            energy=0.5*(y[1]**2+rate*rate*y[0]**2)
            invariant_error=max(invariant_error,abs(energy-initial_energy))
        if record and (i%stride==0 or i==steps):
            samples.append({"t":t,"state":list(y),"analytic":list(reference),"absolute_error":error})
        if i==steps:break
        y=advance(y,f,h,method)
        if any(not math.isfinite(v) or abs(v)>1e9 for v in y):
            raise ValueError("Numerical divergence; reduce step size")
    return {"final_state":list(y),"analytic_final":list(exact(duration)),
            "max_absolute_error":max_error,"energy_drift_max":invariant_error if model=="oscillator" else None,
            "samples":samples}

def stability(model,rate,h,method):
    if model=="logistic":
        return {"scope":"not_assessed_for_nonlinear_model","amplification":None,"nonamplifying":None}
    z=complex(-rate*h,0) if model=="decay" else complex(0,rate*h)
    factor=1+z if method=="euler" else 1+z+z*z/2+z**3/6+z**4/24
    magnitude=abs(factor)
    return {"scope":"linear_test_equation_amplification","amplification":magnitude,"nonamplifying":magnitude<=1+1e-12}

def simulate(model,rate,initial,duration,steps=128,method="rk4",perturbation="1/100"):
    if model not in MODELS or method not in METHODS or type(steps) is not int or not 8<=steps<=2048:
        raise ValueError("Unsupported model, method or step count")
    r=bounded(rate,0.01,10)
    y=bounded(initial,0.01,0.99) if model=="logistic" else bounded(initial,-100,100)
    t=bounded(duration,0.01,20)
    p=bounded(perturbation,0.0001,0.1)
    if r*t>80:
        raise ValueError("Dimensionless time exceeds bound")
    coarse=integrate(model,r,y,t,steps,method,True)
    fine=integrate(model,r,y,t,2*steps,method)
    minus=integrate(model,r*(1-p),y,t,2*steps,method)
    plus=integrate(model,r*(1+p),y,t,2*steps,method)
    sensitivity=[(a-b)/(2*r*p) for a,b in zip(plus["final_state"],minus["final_state"])]
    result={"method_version":VERSION,"model":model,"method":method,
            "parameters":{"rate":r,"initial":y,"duration":t,"steps":steps,"perturbation":p},
            "state_components":["position","velocity"] if model=="oscillator" else ["fraction" if model=="logistic" else "quantity"],
            "coarse":coarse,"fine":fine,
            "refinement":{"step_sizes":[t/steps,t/(2*steps)],
                          "final_state_difference":[abs(a-b) for a,b in zip(coarse["final_state"],fine["final_state"])],
                          "max_error_decreased":fine["max_absolute_error"]<coarse["max_absolute_error"],
                          "convergence_proven":False},
            "stability":stability(model,r,t/steps,method),
            "sensitivity":{"parameter":"rate","rates":[r*(1-p),r,r*(1+p)],
                           "final_states":[minus["final_state"],fine["final_state"],plus["final_state"]],
                           "central_difference":sensitivity,"scope":"local_parameter_perturbation_not_probability_interval"},
            "physical_validation":False,"scientific_claim_verified":False}
    return {**result,"report_sha256":digest(result)}
