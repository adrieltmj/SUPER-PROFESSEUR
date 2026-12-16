"""Bounded nondimensional harmonic oscillator experiment; no external execution."""
import hashlib
import json
import math


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def number(value, low, high):
    if type(value) not in (float, int) or not low <= value <= high or not math.isfinite(value):
        raise ValueError('Invalid numeric input')
    return float(value)


def _simulate(x0, v0, duration, steps, method):
    # Dimensionless equations: x'=v, v'=-x.
    h = duration / steps
    x, v = x0, v0
    energy = (x*x + v*v)/2
    max_error = max_drift = 0.0
    for i in range(1, steps+1):
        if method == 'euler':
            x, v = x+h*v, v-h*x
        elif method == 'rk4':
            # Classical RK4 applied to the linear system.
            a,b = 1-h*h/2+h**4/24, h-h**3/6
            x,v = a*x+b*v, a*v-b*x
        else:
            raise ValueError('Unknown method')
        if not math.isfinite(x) or not math.isfinite(v) or max(abs(x),abs(v))>1e8:
            raise ArithmeticError('Numerical instability')
        t=i*h
        exact_x=x0*math.cos(t)+v0*math.sin(t)
        exact_v=v0*math.cos(t)-x0*math.sin(t)
        max_error=max(max_error, math.hypot(x-exact_x,v-exact_v))
        max_drift=max(max_drift, abs((x*x+v*v)/2-energy))
    return dict(method=method, steps=steps, step_size=h, final=[x,v], max_state_error=max_error, max_energy_drift=max_drift)


def experiment(x0, v0, duration, steps):
    """Compare two discretizations and a known analytic reference at grid points."""
    x0=number(x0,-100,100); v0=number(v0,-100,100)
    duration=number(duration,0.01,20)
    if type(steps) is not int or not 20<=steps<=5000 or duration/steps>0.25:
        raise ValueError('Invalid step budget or resolution')
    inputs=dict(x0=x0,v0=v0,duration=duration,steps=steps)
    euler=_simulate(x0,v0,duration,steps,'euler')
    rk4=_simulate(x0,v0,duration,steps,'rk4')
    refined=_simulate(x0,v0,duration,2*steps,'rk4')
    report=dict(protocol='harmonic-oscillator-v1',inputs=inputs,inputs_sha256=digest(inputs),
                equations=['dx/dt=v','dv/dt=-x'],assumptions=['dimensionless','undamped','linear','unit angular frequency'],
                runs=[euler,rk4,refined], refinement_improves=refined['max_state_error']<rk4['max_state_error'],
                reference='analytic sine/cosine solution',simulation_only=True,
                empirical_validation=False,independent_review=False,novelty_verified=False,training_authorized=False)
    return dict(report,report_sha256=digest(report))
