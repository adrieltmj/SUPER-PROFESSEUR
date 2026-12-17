"""French science examples for levels 3–6; not comprehensive curricula."""
from fractions import Fraction as F
import random
import re
import athena_fundamental_sciences as introductory
from athena_universal_mastery import curriculum
from logos_code_execution_policy import sha

# Each trusted template defines a scoped concept, method, question and exact oracle.
TOPICS = {
    'mathematics:3': ('Dérivation', 'La dérivée de ax² est 2ax, pour tout réel x.', 'f′(x)=2ax', 'Calcule f′({b}) pour f(x)={a}x².', lambda a,b,c: 2*a*b),
    'mathematics:4': ('Méthode d’Euler', 'Un pas explicite approxime une solution locale. Pour une dérivée constante, ce pas est exact.', 'y₁=y₀+h f(t₀,y₀)', 'Avec y₀={a}, f={b} et h=1/{c}, calcule un pas d’Euler.', lambda a,b,c: a+F(b,c)),
    'mathematics:5': ('Convergence', 'Pour n entier positif, 1/n < 1/a équivaut à n>a si a est positif.', 'n_min=a+1', 'Quel est le plus petit entier positif n tel que 1/n < 1/{a} ?', lambda a,b,c: a+1),
    'mathematics:6': ('Contre-exemple arithmétique', 'Une seule valeur incompatible réfute une proposition universelle. Un exemple compatible ne la démontre pas.', 'r=(n²+n) mod 3', 'Une conjecture affirme que n²+n est toujours divisible par 3. Calcule le reste pour n={a}.', lambda a,b,c: (a*a+a)%3),
    'physics:3': ('Champ électrique', 'Dans un champ électrique uniforme, la force électrique sur une charge positive est qE.', 'F=qE', 'Une charge de {a} C est placée dans un champ de {b} N/C. Calcule la norme de la force en N.', lambda a,b,c: a*b),
    'physics:4': ('Ressort idéal', 'Dans le domaine élastique linéaire, la force de rappel s’oppose au déplacement.', 'F=-kx', 'Un ressort de raideur {a} N/m subit un déplacement de +{b} m. Calcule la force algébrique en N dans le modèle idéal.', lambda a,b,c: -a*b),
    'physics:5': ('Quantification de l’énergie', 'Dans un mode idéal, n photons identiques apportent une énergie totale n fois celle d’un photon.', 'E=nε', 'Chaque photon a une énergie de {a} eV. Calcule l’énergie de {b} photons en eV.', lambda a,b,c: a*b),
    'physics:6': ('Test d’un modèle', 'Comparer prédiction et mesure nécessite une tolérance justifiée. Un résidu seul ne valide pas une théorie.', 'r=|y_obs−y_mod|', 'Un modèle prédit {a} J et la mesure donne {b} J. Calcule le résidu absolu en J.', lambda a,b,c: abs(b-a)),
    'chemistry:3': ('Concentration molaire', 'La concentration molaire est la quantité de matière divisée par le volume de solution.', 'C=n/V', 'On dissout {a} mol dans un volume final de {b} L. Calcule C en mol/L.', lambda a,b,c: F(a,b)),
    'chemistry:4': ('Dilution', 'Lors d’une dilution sans perte ni réaction, la quantité de soluté se conserve.', 'C₂=C₁V₁/V₂', 'Une solution de concentration {a} mol/L est diluée d’un volume de {b} mL à {b}×{c} mL. Calcule C₂ en mol/L.', lambda a,b,c: F(a,c)),
    'chemistry:5': ('Cinétique de réaction', 'Pour une loi de vitesse supposée du second ordre, la vitesse est proportionnelle au carré de la concentration.', 'v=kC²', 'Dans ce modèle, k={a} L/(mol·s) et C={b} mol/L. Calcule v en mol/(L·s).', lambda a,b,c: a*b*b),
    'chemistry:6': ('Répétabilité analytique', 'Des mesures répétées renseignent sur la dispersion, pas sur tous les biais systématiques.', 'étendue=max−min', 'Trois mesures de concentration donnent {a}, {b}, {c} mmol/L. Calcule leur étendue en mmol/L.', lambda a,b,c: max(a,b,c)-min(a,b,c)),
    'biology:3': ('Équilibre de Hardy-Weinberg', 'Sous les hypothèses du modèle (notamment accouplements aléatoires et absence de forces évolutives), la fréquence aa est q².', 'f(aa)=q²', 'Dans ce modèle, q={a}/100. Calcule la fréquence du génotype aa sous forme de fraction entre 0 et 1.', lambda a,b,c: F(a,100)**2),
    'biology:4': ('Comparaison de proportions', 'Le rapport de deux proportions non nulles décrit une association et ne démontre pas la causalité.', 'RR=p₁/p₀', 'Deux groupes de 100 organismes ont respectivement {a} et {b} individus présentant un caractère. Calcule le rapport des proportions.', lambda a,b,c: F(a,b)),
    'biology:5': ('Croissance logistique discrète', 'Ce modèle simplifié suppose une capacité K constante et un pas unitaire. Il ne décrit pas toutes les populations.', 'N₁=N₀+rN₀(1−N₀/K)', 'Avec N₀={a}, K=100 et r={b}/100, calcule la population théorique au pas suivant.', lambda a,b,c: a+F(b,100)*a*(1-F(a,100))),
    'biology:6': ('Comparaison expérimentale', 'Une différence de moyennes résume un contraste; randomisation, contrôles et incertitude restent nécessaires.', 'Δ=m_traité−m_témoin', 'La moyenne du groupe traité est {a} mm et celle du témoin {b} mm. Calcule le contraste signé en mm.', lambda a,b,c: a-b),
    'astronomy:3': ('Flux stellaire', 'Pour une source isotrope sans absorption, le flux décroît comme l’inverse du carré de la distance.', 'F₂/F₁=(d₁/d₂)²', 'La distance à une source est multipliée par {a}. Calcule le rapport du nouveau flux à l’ancien.', lambda a,b,c: F(1,a*a)),
    'astronomy:4': ('Parallaxe', 'La distance en parsecs vaut l’inverse de la parallaxe positive en secondes d’arc dans la relation géométrique usuelle.', 'd=1/p', 'Une étoile a une parallaxe de {a} millisecondes d’arc. Calcule la distance géométrique en parsecs.', lambda a,b,c: F(1000,a)),
    'astronomy:5': ('Loi de Hubble-Lemaître', 'À faible décalage spectral, le modèle linéaire relie vitesse de récession cosmologique et distance; les vitesses particulières sont négligées.', 'v=H₀d', 'Avec H₀=70 km/(s·Mpc) et d={a} Mpc, calcule v en km/s.', lambda a,b,c: 70*a),
    'astronomy:6': ('Résidu observationnel', 'Un résidu signé compare l’observation au modèle. Une hypothèse exige plusieurs tests et un contrôle des incertitudes.', 'r=y_obs−y_mod', 'Une mesure de flux donne {a} unités et le modèle {b} unités. Calcule le résidu signé.', lambda a,b,c: a-b),
    'statistics:3': ('Pente d’une droite', 'Pour deux abscisses distinctes, la pente est le rapport de la variation de y à celle de x.', 'β=(y₂−y₁)/(x₂−x₁)', 'Une droite passe par (0,{a}) et ({b},{c}). Calcule sa pente.', lambda a,b,c: F(c-a,b)),
    'statistics:4': ('Variance de la moyenne', 'Pour n observations indépendantes de même variance σ², la variance de leur moyenne est σ²/n.', 'Var(X̄)=σ²/n', 'La variance individuelle vaut {a} et n={b}. Calcule la variance de la moyenne.', lambda a,b,c: F(a,b)),
    'statistics:5': ('Combinaison de deux estimations', 'Dans un modèle de combinaison à poids fixés, une estimation est ramenée vers une valeur de référence; les poids ne sont pas appris ici.', 'θ=w x+(1−w)μ', 'Avec x={a}, μ={b} et w={c}/100, calcule θ.', lambda a,b,c: F(c,100)*a+(1-F(c,100))*b),
    'statistics:6': ('Validation de classification', 'L’exactitude équilibrée est la moyenne des taux de bonnes classifications par classe. Elle ne mesure pas tous les risques du modèle.', 'BA=(sensibilité+spécificité)/2', 'Sur 100 positifs et 100 négatifs, un modèle classe correctement {a} positifs et {b} négatifs. Calcule BA entre 0 et 1.', lambda a,b,c: F(a+b,200)),
}


def lesson(target):
    if target not in TOPICS:
        return introductory.lesson(target)
    title, explanation, formula, _, _ = TOPICS[target]
    return {'target': target, 'title': title, 'explanation': explanation, 'formula': formula,
            'independent_reviewed': False}


def _exercise(target, seed):
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('invalid seed')
    item = lesson(target)
    rng = random.Random(seed)
    a,b,c = (rng.randint(2,20) for _ in range(3))
    _,_,_,template,oracle = TOPICS[target]
    public = {'target': target, 'question': template.format(a=a,b=b,c=c), 'options': [],
              'answer_format': 'nombre_ou_fraction', 'unit': 'voir énoncé'}
    public['id'] = sha(public)
    return public, str(F(oracle(a,b,c))), item


def exercise(target, seed):
    return _exercise(target, seed)[0] if target in TOPICS else introductory.exercise(target, seed)


def grade(target, seed, exercise_id, response):
    if target not in TOPICS:
        return introductory.grade(target, seed, exercise_id, response)
    public, answer, item = _exercise(target, seed)
    if exercise_id != public['id'] or not isinstance(response, str) or not 1 <= len(response.strip()) <= 64:
        raise ValueError('invalid exercise or response')
    value = response.strip()
    if not re.fullmatch(r'[+-]?[0-9]{1,18}(?:[.,][0-9]{1,18}|/[1-9][0-9]{0,17})?', value):
        raise ValueError('bounded numeric answer required')
    return {'passed': F(value.replace(',', '.')) == F(answer), 'answer': answer,
            'explanation': item['explanation'], 'formula': item['formula'], 'mastery_certified': False}


def coverage():
    targets = {r['id'] for r in curriculum()['targets'] if r['family'] == 'fundamentals'}
    actual = set(TOPICS) | set(introductory.LESSONS)
    if actual != targets or set(TOPICS) & set(introductory.LESSONS):
        raise ValueError('curriculum mismatch')
    return {'targets_with_example': sorted(actual), 'family_targets': len(targets),
            'expertise_certified': False, 'independent_reviewed': False}
