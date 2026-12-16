"""Explicit synthetic oscillator research cycle; no empirical claims or training."""
from fractions import Fraction
from .theoria import discover
from .hephaestus_lab import experiment
from .scientific_learning import LearningJournal
from .veritas_supreme import digest


def oscillator_cycle(fitting, reserved, duration=6, steps=60, tolerance='1/10000'):
    """Fit normalized initial energy at rest; compare with held-out RK4 energy.

    The solver already embodies the oscillator equations. Agreement is a
    numerical consistency check, not independent physical evidence.
    """
    if not isinstance(fitting,list) or not isinstance(reserved,list) or not 3<=len(fitting)<=8 or not 2<=len(reserved)<=8:
        raise ValueError('Invalid amplitude count')
    amplitudes=fitting+reserved
    if any(type(x) is not int or not 1<=x<=100 for x in amplitudes) or len(set(amplitudes))!=len(amplitudes):
        raise ValueError('Amplitudes must be distinct positive bounded integers')
    if type(steps) is not int or not 20<=steps<=1000:
        raise ValueError('Invalid cycle step budget')
    from .theoria import rational
    tol=rational(tolerance)
    if not 0<=tol<=1:
        raise ValueError('Invalid absolute energy tolerance')
    train=[dict(x=[str(a)],y=str(Fraction(a*a,2))) for a in fitting]
    held=[]; simulations=[]
    for a in reserved:
        report=experiment(a,0,duration,steps)
        run=report['runs'][-1]
        x,v=run['final']; energy=(x*x+v*v)/2
        # A bounded rational representation for THEORIA, at 1e-6 resolution.
        rounded=Fraction(round(energy*1000000),1000000)
        held.append(dict(x=[str(a)],y=str(rounded),tolerance=str(tol)))
        simulations.append(dict(amplitude=a,energy=str(rounded),rounding_bound='1/2000000',
                                max_energy_drift=run['max_energy_drift'],report=report))
    model=discover([[0,0,0]],[0,0,0],train,held)
    # Reserve a rounding margin and require the observed numerical drift to fit it.
    adequate=all(Fraction.from_float(s['max_energy_drift'])+Fraction(1,2000000)<=tol for s in simulations)
    status=('consistent_synthetic_model' if model['status']=='consistent_with_reserved' and adequate
            else 'inconclusive_numeric_resolution' if not adequate else 'model_not_supported')
    journal=LearningJournal()
    ident=journal.propose('Normalized oscillator energy prediction: '+digest([train,held]),'physics','IDENTITAS')
    journal.evidence(ident,digest(model),'exact monomial fit and rounded simulation comparison',
                     'supports' if status=='consistent_synthetic_model' else 'inconclusive')
    result=dict(protocol='identitas-oscillator-cycle-v1',training_samples=train,reserved_samples=held,
                simulations=simulations,model=model,numerical_resolution_adequate=adequate,status=status,
                journal=journal.export(),claim=journal.state(ident),
                simulation_only=True,empirical_validation=False,external_review=False,
                novelty_verified=False,training_authorized=False,network_authorized=False)
    return dict(result,report_sha256=digest(result))
