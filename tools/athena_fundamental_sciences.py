"""French introductory science lessons and reproducible exercises; no mastery claim."""
from fractions import Fraction
import random
import re
from athena_universal_mastery import curriculum
from logos_code_execution_policy import sha

LESSONS = {
    'mathematics:1': ('Arithmétique', 'Une somme de groupes égaux se calcule par multiplication.', 'n × q'),
    'mathematics:2': ('Équation linéaire', 'Pour isoler x, soustraire b puis diviser par a non nul.', 'x = (c − b)/a'),
    'physics:1': ('Vitesse moyenne', 'Diviser la distance parcourue par la durée positive. Ce calcul ne donne pas la vitesse instantanée.', 'v = d/t'),
    'physics:2': ('Deuxième loi de Newton', 'Dans un référentiel inertiel, la force résultante vaut la masse constante fois son accélération.', 'F = ma'),
    'chemistry:1': ('Fraction massique', 'La masse du soluté divisée par la masse totale de la solution donne sa fraction massique.', 'w = m_soluté/m_solution'),
    'chemistry:2': ('Conservation des atomes', 'Dans 2 H₂ + O₂ → 2 H₂O, les nombres d’atomes sont conservés. La réaction est supposée complète.', '2 H₂ + O₂ → 2 H₂O'),
    'biology:1': ('Besoins des plantes', 'Une plante verte photosynthétique utilise notamment lumière, eau et dioxyde de carbone pour produire de la matière organique.', 'Photosynthèse'),
    'biology:2': ('Hérédité mendélienne', 'Dans un modèle simple Aa × Aa, chaque parent transmet A ou a avec une probabilité de 1/2. Les transmissions sont indépendantes.', 'P(aa) = 1/4'),
    'astronomy:1': ('Saisons terrestres', 'L’inclinaison de l’axe terrestre modifie la durée du jour et l’angle d’incidence du Soleil au fil de l’orbite.', 'Inclinaison axiale'),
    'astronomy:2': ('Période orbitale', 'Dans un modèle à période constante, le nombre de tours est la durée totale divisée par la période.', 'n = t/T'),
    'statistics:1': ('Moyenne arithmétique', 'Additionner les observations puis diviser par leur nombre. Une moyenne ne décrit pas toute la dispersion.', 'm = Σx/n'),
    'statistics:2': ('Probabilité équiprobable', 'Pour des issues élémentaires équiprobables, diviser le nombre d’issues favorables par le total.', 'P = f/n'),
}


def lesson(target):
    if not isinstance(target, str) or target not in LESSONS:
        raise ValueError('unknown lesson')
    title, explanation, formula = LESSONS[target]
    return {'target': target, 'title': title, 'explanation': explanation,
            'formula': formula, 'independent_reviewed': False}


def _exercise(target, seed):
    item = lesson(target)
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('invalid seed')
    r = random.Random(seed)
    a, b, c = (r.randint(2, 20) for _ in range(3))
    options = []
    unit = 'sans unité'
    if target == 'mathematics:1':
        q, ans = f'{a} groupes de {b} objets. Combien d’objets au total ?', a*b
    elif target == 'mathematics:2':
        q, ans = f'Résous {a}x + {b} = {a*c+b}.', c
    elif target == 'physics:1':
        q, ans, unit = f'Un mobile parcourt {a*b} m en {b} s. Calcule sa vitesse moyenne.', a, 'm/s'
    elif target == 'physics:2':
        q, ans, unit = f'Une masse de {a} kg accélère à {b} m/s². Calcule la norme de la force résultante.', a*b, 'N'
    elif target == 'chemistry:1':
        q, ans = f'Une solution contient {a} g de soluté et {b} g de solvant. Calcule sa fraction massique (entre 0 et 1).', Fraction(a,a+b)
    elif target == 'chemistry:2':
        q, ans = f'Avec {2*a} molécules H₂ et {a} molécules O₂, combien de molécules H₂O obtient-on si la réaction est complète ?', 2*a
    elif target == 'biology:1':
        q = 'Quel gaz fournit le carbone assimilé par une plante verte lors de la photosynthèse ?'
        ans, options = 'Dioxyde de carbone', ['Dioxyde de carbone', 'Diazote', 'Hélium']
    elif target == 'biology:2':
        q, ans = 'Dans le modèle mendélien Aa × Aa, quelle est la probabilité d’un descendant aa (entre 0 et 1) ?', Fraction(1,4)
    elif target == 'astronomy:1':
        q = 'Quelle est la cause principale de l’alternance des saisons terrestres ?'
        ans, options = 'Inclinaison de l’axe terrestre', ['Inclinaison de l’axe terrestre', 'Rotation quotidienne seule', 'Distance Terre-Lune']
    elif target == 'astronomy:2':
        q, ans = f'Un astre a une période orbitale constante de {b} jours. Combien de tours effectue-t-il en {a*b} jours ?', a
    elif target == 'statistics:1':
        q, ans = f'Calcule la moyenne des observations {a}, {b}, {c}.', Fraction(a+b+c,3)
    else:
        q, ans = f'Un sac contient {a} boules rouges et {b} bleues. On tire une boule uniformément. Quelle est la probabilité de rouge (entre 0 et 1) ?', Fraction(a,a+b)
    if options:
        r.shuffle(options)
    public = {'target': target, 'question': q, 'options': options, 'unit': unit,
              'answer_format': 'option_exacte' if options else 'nombre_ou_fraction'}
    public['id'] = sha(public)
    return public, str(ans), item


def exercise(target, seed):
    return _exercise(target, seed)[0]


def grade(target, seed, exercise_id, response):
    public, answer, item = _exercise(target, seed)
    if exercise_id != public['id'] or not isinstance(response, str) or not 1 <= len(response.strip()) <= 64:
        raise ValueError('invalid exercise or response')
    value = response.strip()
    if public['options']:
        passed = value == answer
    else:
        if not re.fullmatch(r'[+-]?[0-9]{1,18}(?:[.,][0-9]{1,18}|/[1-9][0-9]{0,17})?', value):
            raise ValueError('bounded numeric answer required')
        passed = Fraction(value.replace(',', '.')) == Fraction(answer)
    return {'passed': passed, 'answer': answer, 'explanation': item['explanation'],
            'formula': item['formula'], 'mastery_certified': False}


def coverage():
    targets = {r['id'] for r in curriculum()['targets'] if r['family'] == 'fundamentals'}
    if not set(LESSONS) <= targets:
        raise ValueError('curriculum mismatch')
    return {'introductory_lessons': sorted(LESSONS), 'family_targets': len(targets),
            'expertise_certified': False, 'independent_reviewed': False}
