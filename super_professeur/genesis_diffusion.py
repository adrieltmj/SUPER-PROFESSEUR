"""Bounded one-dimensional heat equation, fixed zero boundary conditions."""
import math
from .genesis_simulation import bounded
from .science import digest

def solve(diffusivity,length,duration,cells=32,steps=256,mode=1):
    if type(cells) is not int or not 8<=cells<=128 or type(steps) is not int or not 8<=steps<=4096 or type(mode) is not int or not 1<=mode<=min(4,cells-1):
        raise ValueError("Invalid grid or mode")
    alpha=bounded(diffusivity,0.0001,10);L=bounded(length,0.1,100);T=bounded(duration,0.0001,20)
    dx=L/cells;dt=T/steps;r=alpha*dt/dx**2
    if r>0.5:raise ValueError("Explicit heat scheme unstable; increase steps or reduce cells")
    def integrate(n,m):
        h=L/n;k=T/m;ratio=alpha*k/(h*h)
        y=[math.sin(mode*math.pi*i/n) for i in range(n+1)];y[0]=y[-1]=0.
        initial_norm=sum(x*x for x in y);previous=initial_norm
        nonincreasing=True
        for _ in range(m):
            y=[0.]+[y[i]+ratio*(y[i-1]-2*y[i]+y[i+1]) for i in range(1,n)]+[0.]
            norm=sum(x*x for x in y)
            if norm>previous+1e-10:nonincreasing=False
            previous=norm
        decay=math.exp(-alpha*(mode*math.pi/L)**2*T)
        exact=[math.sin(mode*math.pi*i/n)*decay for i in range(n+1)];exact[0]=exact[-1]=0.
        error=max(abs(a-b) for a,b in zip(y,exact))
        if not all(math.isfinite(x) for x in y) or not nonincreasing:raise RuntimeError("Diffusion invariant failure")
        return {"max_error":error,"discrete_l2_nonincreasing":nonincreasing,
                "samples":[{"x":i*h,"temperature":v,"analytic":exact[i]} for i,v in enumerate(y)]}
    coarse=integrate(cells,steps)
    fine=integrate(2*cells,4*steps)
    data={"model":"heat_equation_1d","method":"explicit_centered_difference","diffusion_number":r,
          "stability_condition_satisfied":True,"coarse":coarse,"fine_max_error":fine["max_error"],
          "refinement_error_decreased":fine["max_error"]<coarse["max_error"],
          "boundary_conditions":"zero_dirichlet","initial_condition":"unit_sine_mode",
          "physical_validation":False,"scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}
