"""Original French synthetic science problems; fixed family-separated splits."""
from fractions import Fraction as F
import json
import random
from pathlib import Path
if __package__:
    from .logos_code_execution_policy import canonical, sha
    from .athena_universal_mastery import curriculum
else:
    from logos_code_execution_policy import canonical, sha
    from athena_universal_mastery import curriculum


VERSION = 'athena-science-corpus-v1'
SPLITS = ('train', 'validation', 'holdout')
# subject, level, split, family, question, rule, unit, exact reference
FAMILIES = (
    ('mathematics',3,'train','arithmetic_series','Suite arithmétique de premier terme {a}, raison {b}, {c} termes. Calcule la somme.', 'S=n(2u₁+(n−1)r)/2','',lambda a,b,c:F(c*(2*a+(c-1)*b),2)),
    ('mathematics',3,'train','determinant','Calcule le déterminant de la matrice [[{a},{b}],[1,{c}]].','det=ad−bc','',lambda a,b,c:a*c-b),
    ('mathematics',3,'train','integral_linear','Calcule l’intégrale de {a}x sur [0,{b}].','∫kx dx=kx²/2','',lambda a,b,c:F(a*b*b,2)),
    ('mathematics',3,'validation','cubic_derivative','Pour f(x)={a}x³, calcule f′({b}).','f′(x)=3kx²','',lambda a,b,c:3*a*b*b),
    ('mathematics',3,'holdout','geometric_series','Suite géométrique de premier terme {a}, raison 2, {b} termes. Calcule la somme.','S=u₁(2ⁿ−1)','',lambda a,b,c:a*(2**b-1)),
    ('physics',2,'train','kinetic_energy','Masse {a} kg, vitesse {b} m/s. Calcule l’énergie cinétique classique.','E=mv²/2','J',lambda a,b,c:F(a*b*b,2)),
    ('physics',3,'train','series_resistance','Deux résistances idéales de {a} et {b} Ω sont en série. Calcule leur résistance équivalente.','R=R₁+R₂','Ω',lambda a,b,c:a+b),
    ('physics',2,'train','pressure','Force normale uniforme de {a} N sur {b} m². Calcule la pression.','p=F/A','Pa',lambda a,b,c:F(a,b)),
    ('physics',3,'validation','momentum','Mobile de masse {a} kg à vitesse {b} m/s. Calcule la norme de sa quantité de mouvement classique.','p=mv','kg·m/s',lambda a,b,c:a*b),
    ('physics',3,'holdout','buoyancy','Volume immergé {a} L dans l’eau de masse volumique 1000 kg/m³; g=10 m/s². Calcule la poussée d’Archimède.','F=ρgV; 1 L=0,001 m³','N',lambda a,b,c:10*a),
    ('chemistry',3,'train','amount_substance','Échantillon abstrait de {a} g, masse molaire {b} g/mol. Calcule la quantité de matière.','n=m/M','mol',lambda a,b,c:F(a,b)),
    ('chemistry',3,'train','reaction_yield','Rendement théorique {a} g; masse obtenue {a}/{b} g. Calcule le rendement en pourcentage.','η=100 m_obtenue/m_théorique','%',lambda a,b,c:F(100,b)),
    ('chemistry',3,'train','mole_fraction','Mélange idéal de {a} mol de A et {b} mol de B. Calcule la fraction molaire de A.','x_A=n_A/(n_A+n_B)','',lambda a,b,c:F(a,a+b)),
    ('chemistry',3,'validation','molality','Une solution contient {a} mol de soluté dans {b} kg de solvant. Calcule la molalité.','b=n_soluté/m_solvant','mol/kg',lambda a,b,c:F(a,b)),
    ('chemistry',3,'holdout','ideal_gas_pressure','Gaz parfait avec nRT={a} J et V={b} m³. Calcule sa pression.','p=nRT/V; J/m³=Pa','Pa',lambda a,b,c:F(a,b)),
    ('biology',3,'train','population_density','Une population de {a} centaines d’organismes occupe {b} hectares. Calcule sa densité moyenne.','D=N/A','organismes/ha',lambda a,b,c:F(100*a,b)),
    ('biology',3,'train','magnification','Image de {a} mm d’un objet de {b} µm. Calcule le grossissement linéaire.','G=taille_image/taille_objet; 1 mm=1000 µm','',lambda a,b,c:F(1000*a,b)),
    ('biology',3,'train','growth_rate','Population initiale {a} centaines, finale {b} centaines. Calcule la variation relative signée.','r=(N_final−N_initial)/N_initial','',lambda a,b,c:F(b-a,a)),
    ('biology',3,'validation','allele_frequency','Population diploïde: {a} AA, {b} Aa, {c} aa. Calcule la fréquence de l’allèle A.','f(A)=(2N_AA+N_Aa)/(2N_total)','',lambda a,b,c:F(2*a+b,2*(a+b+c))),
    ('biology',3,'holdout','doubling_population','Une culture théorique commence à {a} cellules et double exactement {b} fois, sans mortalité. Calcule l’effectif final.','N=N₀2ⁿ','cellules',lambda a,b,c:a*2**b),
    ('astronomy',2,'train','light_travel','Distance {a} millions de km; vitesse de la lumière arrondie à 300000 km/s. Calcule le temps de trajet.','t=d/c','s',lambda a,b,c:F(10*a,3)),
    ('astronomy',3,'train','orbital_speed','Orbite circulaire de circonférence {a} millions de km, période {b} millions de s. Calcule la vitesse orbitale.','v=C/T','km/s',lambda a,b,c:F(a,b)),
    ('astronomy',3,'train','redshift','Longueur d’onde au repos {a} centaines de nm; observée {a} centaines + {b} nm. Calcule le décalage spectral relatif z.','z=(λ_obs−λ_repos)/λ_repos','',lambda a,b,c:F(b,100*a)),
    ('astronomy',3,'validation','angular_rate','Déplacement apparent de {a} secondes d’arc en {b} années. Calcule le mouvement propre moyen.','μ=Δθ/Δt','arcsec/an',lambda a,b,c:F(a,b)),
    ('astronomy',3,'holdout','small_angle','Objet à {a} millions de km sous un angle de {b} microradians. Estime sa taille avec l’approximation des petits angles.','L≈dθ; 1 µrad=10⁻⁶ rad','km',lambda a,b,c:a*b),
    ('statistics',3,'train','weighted_mean','Moyenne pondérée de {a} avec poids {b} et de {c} avec poids 1. Calcule le résultat.','m=(w₁x₁+w₂x₂)/(w₁+w₂)','',lambda a,b,c:F(a*b+c,b+1)),
    ('statistics',3,'train','sample_variance','Échantillon de deux valeurs {a} et {b}. Calcule la variance d’échantillon corrigée (diviseur n−1).','s²=(x₁−x₂)²/2','',lambda a,b,c:F((a-b)**2,2)),
    ('statistics',2,'train','independent_events','Deux événements indépendants ont des probabilités {a}/100 et {b}/100. Calcule la probabilité de leur intersection.','P(A∩B)=P(A)P(B)','',lambda a,b,c:F(a*b,10000)),
    ('statistics',3,'validation','conditional_probability','P(A∩B)={a}/100 et P(B)=({a}+{b})/100. Calcule P(A|B).','P(A|B)=P(A∩B)/P(B)','',lambda a,b,c:F(a,a+b)),
    ('statistics',3,'holdout','two_point_expectation','Une variable vaut {a} avec probabilité {b}/100, sinon {c}. Calcule son espérance.','E(X)=px+(1−p)y','',lambda a,b,c:F(a*b+c*(100-b),100)),
)


def generate():
    targets = {r['id'] for r in curriculum()['targets']}
    out = {s: [] for s in SPLITS}
    seen, families = set(), set()
    for subject,level,split,family,question,rule,unit,oracle in FAMILIES:
        target = f'{subject}:{level}'
        if target not in targets or family in families:
            raise ValueError('invalid corpus family')
        families.add(family)
        rng = random.Random(f'{VERSION}:{family}')
        for a in range(2,14):
            b,c = rng.randint(2,13),rng.randint(2,13)
            prompt = question.format(a=a,b=b,c=c)
            fingerprint = sha(prompt)
            if fingerprint in seen:
                raise ValueError('duplicate prompt')
            seen.add(fingerprint)
            result = str(F(oracle(a,b,c)))
            row = {'target':target,'discipline':subject,'family':family,'split':split,
                   'prompt':prompt,'answer':f'Méthode : {rule}. Résultat : {result} {unit}'.strip(),
                   'expected':result,'unit':unit,'origin':VERSION,'rights':'original',
                   'independent_reviewed':False,'prompt_sha256':fingerprint}
            out[split].append({**row,'id':sha(row)})
    return out


def manifest(rows):
    if rows != generate():
        raise ValueError('noncanonical corpus')
    return {'version':VERSION,'splits':{s:{'rows':len(v),'families':len({r['family'] for r in v}),
                'sha256':sha(v)} for s,v in rows.items()},'total':sum(map(len,rows.values())),
            'independent_reviewed':False,'semantic_contamination_checked':False,'training_authorized':False}


def export(path):
    rows = generate()
    summary = manifest(rows)
    path = Path(path)
    path.mkdir(parents=True,exist_ok=False)
    for split,values in rows.items():
        (path/(split+'.jsonl')).write_bytes(b''.join(canonical(r)+b'\n' for r in values))
    (path/'manifest.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return summary


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True)
    print(json.dumps(export(p.parse_args().output),indent=2))
