"""Reference laboratories; numerical agreement is not proof of physical novelty."""
import math

def _number(v,lo,hi):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError("numeric input outside bounds")
    return float(v)

def sparse_dynamics(states,derivatives,holdout,*,threshold=0.05):
    import numpy as np
    import pysindy as ps
    def vector(v):
        if not isinstance(v,list) or not 5<=len(v)<=500:
            raise ValueError("invalid sample count")
        return np.array([_number(x,-1000,1000) for x in v]).reshape(-1,1)
    x,y=vector(states),vector(derivatives)
    if x.shape!=y.shape or np.ptp(x)==0:
        raise ValueError("invalid training pairs")
    if not isinstance(holdout,list) or not 5<=len(holdout)<=500 or any(not isinstance(r,list) or len(r)!=2 for r in holdout):
        raise ValueError("invalid holdout pairs")
    h=vector([r[0] for r in holdout])
    dy=vector([r[1] for r in holdout])
    if set(x[:,0])&set(h[:,0]):
        raise ValueError("overlapping state coordinates")
    model=ps.SINDy(feature_library=ps.PolynomialLibrary(degree=2),optimizer=ps.STLSQ(threshold=_number(threshold,0,1),alpha=0.0))
    model.fit(x,t=1.0,x_dot=y)
    prediction=model.predict(h)
    return {"coefficients":model.coefficients().tolist(),"equations":model.equations(),
            "holdout_mae":float(np.mean(np.abs(prediction-dy))),"novelty_verified":False}

def ideal_gas(temperature,pressure):
    import cantera as ct
    t=_number(temperature,250,1000)
    p=_number(pressure,10000,2000000)
    gas=ct.Solution("air.yaml")
    gas.TPX=t,p,{"N2":0.79,"O2":0.21}
    expected=p*gas.mean_molecular_weight/(ct.gas_constant*t)
    return {"density_kg_m3":float(gas.density),"cp_j_kg_k":float(gas.cp_mass),
            "ideal_gas_residual":float(abs(gas.density-expected)),
            "experimental_validation":False}

def harmonic_energy(displacement,stiffness):
    import openmm as mm
    from openmm import unit
    d=_number(displacement,-2,2)
    k=_number(stiffness,0.01,1000)
    system=mm.System()
    system.addParticle(1.0*unit.dalton)
    force=mm.CustomExternalForce("0.5*k*x*x")
    force.addGlobalParameter("k",k)
    force.addParticle(0,[])
    system.addForce(force)
    integrator=mm.VerletIntegrator(0.001*unit.picoseconds)
    context=mm.Context(system,integrator,mm.Platform.getPlatformByName("Reference"))
    try:
        context.setPositions([mm.Vec3(d,0,0)]*unit.nanometer)
        energy=context.getState(getEnergy=True).getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole)
        return {"energy_kj_mol":float(energy),"analytic_error":abs(float(energy)-0.5*k*d*d),
                "physical_validation":False}
    finally:
        del context
        del integrator

def diffusion_steady(left,right,*,cells=40):
    import numpy as np
    from fipy import Grid1D, CellVariable, DiffusionTerm
    left,right=_number(left,0,1000),_number(right,0,1000)
    if type(cells) is not int or not 10<=cells<=200:
        raise ValueError("invalid mesh size")
    mesh=Grid1D(nx=cells,dx=1.0/cells)
    var=CellVariable(mesh=mesh,value=0.0)
    var.constrain(left,mesh.facesLeft)
    var.constrain(right,mesh.facesRight)
    DiffusionTerm(coeff=1.0).solve(var=var)
    x=np.asarray(mesh.cellCenters[0])
    y=np.asarray(var.value)
    return {"coordinates":x.tolist(),"values":y.tolist(),
            "max_analytic_error":float(np.max(np.abs(y-(left+(right-left)*x)))),
            "experimental_validation":False}
