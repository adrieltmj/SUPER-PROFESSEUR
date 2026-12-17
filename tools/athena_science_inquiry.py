"""Bounded interval reasoning and synthetic multidisciplinary research cases."""
from fractions import Fraction as F
from dataclasses import dataclass
from logos_code_execution_policy import sha


@dataclass(frozen=True)
class Interval:
    low: F
    high: F

    def __post_init__(self):
        if (type(self.low) is not F or type(self.high) is not F or self.low > self.high
                or any(abs(x.numerator) > 10**18 or x.denominator > 10**18 for x in (self.low, self.high))):
            raise ValueError('invalid bounded rational interval')

    def __add__(self, other):
        return Interval(self.low+other.low, self.high+other.high)

    def __sub__(self, other):
        return Interval(self.low-other.high, self.high-other.low)

    def __mul__(self, other):
        values = [a*b for a in (self.low,self.high) for b in (other.low,other.high)]
        return Interval(min(values),max(values))

    def __truediv__(self, other):
        if other.low <= 0 <= other.high:
            raise ValueError('denominator interval contains zero')
        return self*Interval(1/other.high,1/other.low)

    def export(self):
        return [str(self.low),str(self.high)]


def measured(center, radius):
    if type(center) is not int or type(radius) is not int or not 0 <= radius <= 10000 or abs(center) > 10000:
        raise ValueError('bounded integer measurements required')
    return Interval(F(center-radius),F(center+radius))


def compare(prediction, observation, tolerance):
    """Worst-case bounds, not confidence intervals or statistical significance."""
    if not isinstance(prediction, Interval) or not isinstance(observation, Interval) or type(tolerance) is not F or not 0 <= tolerance <= 10000:
        raise ValueError('invalid comparison')
    residual = observation-prediction
    if residual.low >= -tolerance and residual.high <= tolerance:
        verdict = 'compatible_within_bounds'
    elif residual.low > tolerance or residual.high < -tolerance:
        verdict = 'incompatible_within_bounds'
    else:
        verdict = 'inconclusive'
    return {'residual':residual.export(),'tolerance':str(tolerance),'verdict':verdict,
            'statistical_significance_established':False,'theory_proven':False}


CASES = {
    'physics_statistics': ('Vitesse moyenne', ['physics','statistics','mathematics'], 'v=d/t', 'm/s'),
    'chemistry_mathematics': ('Concentration massique', ['chemistry','mathematics'], 'C=m/V', 'g/L'),
    'biology_statistics': ('Proportion observée', ['biology','statistics'], 'p=k/n', 'sans unité'),
    'astronomy_physics': ('Flux relatif', ['astronomy','physics','mathematics'], 'F/F₀=1/r²', 'sans unité'),
}


def study(case, first, second, observed, tolerance_milli):
    """Fixed synthetic tasks; inputs are (integer center, integer radius).

    Astronomy uses first as dimensionless distance ratio and second=(1,0).
    Biology uses count bounds and requires a possible proportion in [0,1].
    Observations and tolerance are in thousandths of the output unit.
    """
    if not isinstance(case,str) or case not in CASES or type(tolerance_milli) is not int or not 0 <= tolerance_milli <= 10000:
        raise ValueError('invalid study')
    if any(type(x) not in (tuple,list) or len(x)!=2 for x in (first,second,observed)):
        raise ValueError('measurement pair required')
    a,b,o = (measured(*x) for x in (first,second,observed))
    if a.low < 0 or b.low <= 0 or o.low < 0:
        raise ValueError('nonnegative quantities and positive denominator required')
    if case == 'astronomy_physics':
        if a.low <= 0 or b != measured(1,0):
            raise ValueError('positive distance ratio and fixed reference required')
        predicted = measured(1,0)/(a*a)
    else:
        if case == 'biology_statistics' and a.high > b.low:
            raise ValueError('count bounds must not exceed population bounds')
        predicted = a/b
    observation = o/measured(1000,0)
    if case == 'biology_statistics' and observation.high > 1:
        raise ValueError('observed proportion outside unit interval')
    title,disciplines,formula,unit = CASES[case]
    report = {'case':case,'title':title,'disciplines':list(disciplines),'formula':formula,'unit':unit,
              'inputs':[a.export(),b.export()],'prediction':predicted.export(),'observation':observation.export(),
              'comparison':compare(predicted,observation,F(tolerance_milli,1000)),
              'method':'Propager les bornes, fixer la tolérance avant observation, comparer les intervalles, puis discuter les hypothèses et les biais.',
              'limitations':'Bornes déterministes, entrées fictives; aucune distribution ni covariance estimée.',
              'physical_experiment':False,'mastery_certified':False}
    return {**report,'sha256':sha(report)}
