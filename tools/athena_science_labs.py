"""Six bounded virtual science laboratories; no physical experiment or mastery claim."""
from fractions import Fraction as F
from itertools import product
from math import comb
from athena_universal_mastery import curriculum
from logos_code_execution_policy import sha

LABS = {
    'mathematics': ('Induction et identité', 'Comparer la somme des n premiers entiers à n(n+1)/2. La vérification finie ne remplace pas la preuve.', 'mathématiques: somme'),
    'physics': ('Chute libre idéale', 'Comparer Euler explicite et la solution exacte, sans frottement, avec g=10 m/s² et départ au repos.', 'physique: distance'),
    'chemistry': ('Bilan stœchiométrique virtuel', 'Pour 2 H₂ + O₂ → 2 H₂O, comparer les nombres d’atomes avant et après une réaction complète idéale. Aucun protocole de manipulation réelle.', 'chimie: conservation'),
    'biology': ('Ségrégation mendélienne', 'Énumérer les transmissions équiprobables de deux parents Aa. Ce modèle ne représente pas tous les mécanismes héréditaires.', 'biologie: fréquences'),
    'astronomy': ('Relation inverse du carré', 'Comparer les flux relatifs d’une source isotrope sans absorption à différentes distances.', 'astronomie: flux'),
    'statistics': ('Distribution binomiale exacte', 'Énumérer les probabilités du nombre de succès dans n essais de Bernoulli indépendants, p=1/2.', 'statistiques: probabilité'),
}


def run(subject, n):
    if not isinstance(subject, str) or subject not in LABS:
        raise ValueError('unknown laboratory')
    if type(n) is not int or not 2 <= n <= 32:
        raise ValueError('integer parameter 2..32 required')
    title, method, _ = LABS[subject]
    rows = []
    if subject == 'mathematics':
        total = 0
        for k in range(1, n+1):
            total += k
            rows.append({'k': k, 'sum': str(total), 'formula': str(k*(k+1)//2)})
        result = {'all_equal': all(r['sum']==r['formula'] for r in rows),
                  'proof': 'S₁=1. Si Sₖ=k(k+1)/2, alors Sₖ₊₁=Sₖ+k+1=(k+1)(k+2)/2. Par récurrence, la formule vaut pour tout entier n≥1.'}
    elif subject == 'physics':
        h = F(1,n); x = v = F(0)
        for k in range(n+1):
            t = k*h; exact = 5*t*t
            rows.append({'t_s': str(t), 'euler_m': str(x), 'exact_m': str(exact)})
            if k < n:
                x += h*v; v += 10*h
        result = {'error_m': str(5-x), 'exact_final_m': '5', 'step_s': str(h)}
    elif subject == 'chemistry':
        # Initial inventories are abstract molecule counts, not experimental quantities.
        hydrogen, oxygen = n, n//2+1
        extent = min(hydrogen//2, oxygen)
        remaining_h, remaining_o = hydrogen-2*extent, oxygen-extent
        water = 2*extent
        rows = [{'species': s, 'before': a, 'after': b} for s,a,b in
                [('H2',hydrogen,remaining_h),('O2',oxygen,remaining_o),('H2O',0,water)]]
        result = {'hydrogen_conserved': 2*hydrogen==2*remaining_h+2*water,
                  'oxygen_conserved': 2*oxygen==2*remaining_o+water, 'water': water}
    elif subject == 'biology':
        genotypes = [''.join(sorted(pair)) for pair in product('Aa',repeat=2)]
        for g in ('AA','Aa','aa'):
            p = F(genotypes.count(g),4)
            rows.append({'genotype':g,'probability':str(p),'expected_count':str(n*p)})
        result = {'probability_sum': str(sum(F(r['probability']) for r in rows)),
                  'expected_recessive': str(F(n,4))}
    elif subject == 'astronomy':
        for d in range(1,n+1):
            rows.append({'relative_distance':d,'relative_flux':str(F(1,d*d))})
        result = {'final_relative_flux':rows[-1]['relative_flux'], 'inverse_square':True}
    else:
        for k in range(n+1):
            rows.append({'successes':k,'probability':str(F(comb(n,k),2**n))})
        result = {'probability_sum':str(sum(F(r['probability']) for r in rows)),
                  'expected_successes':str(sum(r['successes']*F(r['probability']) for r in rows)),
                  'variance':str(F(n,4))}
    report = {'subject':subject, 'title':title, 'method':method, 'parameter':n,
              'rows':rows,'result':result,'physical_experiment':False,
              'independent_reviewed':False,'mastery_certified':False}
    return {**report,'sha256':sha(report)}


def coverage():
    targets = {r['discipline'] for r in curriculum()['targets'] if r['family']=='fundamentals'}
    if set(LABS)!=targets:
        raise ValueError('curriculum mismatch')
    return {'laboratories': sorted(LABS), 'scope':'virtual_examples', 'mastery_certified':False}
