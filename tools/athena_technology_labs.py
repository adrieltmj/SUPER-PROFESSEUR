"""Deterministic, bounded virtual experiments; no real devices, networks or model training."""
from fractions import Fraction as F

if __package__:
    from .athena_universal_mastery import curriculum
    from .logos_code_execution_policy import sha
else:
    from athena_universal_mastery import curriculum
    from logos_code_execution_policy import sha

LABS = {
    'computing': (
        'Recherche linéaire et dichotomique',
        'Comparer le nombre de comparaisons de clés sur le même tableau trié, pour chaque cible entière et deux cibles absentes.',
        'La dichotomie suppose ici un tableau trié avec accès direct. Les comparaisons ne mesurent pas le temps réel.'),
    'ai': (
        'Seuil de classification',
        'Explorer les seuils entiers sur des scores synthétiques étiquetés; calculer la matrice de confusion et les métriques exactes.',
        'Les scores sont artificiels, sans entraînement ni mesure de généralisation. Une précision sans prédiction positive est indéfinie.'),
    'robotics': (
        'Commande discrète d’un système idéal',
        'Comparer trois gains dans le modèle normalisé x[k+1] = x[k] + K(1-x[k]), x[0]=0.',
        'Ce modèle scalaire sans délai, bruit ni saturation ne garantit aucune stabilité sur robot réel.'),
    'electronics': (
        'Diviseur de tension chargé',
        'Comparer la tension idéale sans charge à celle obtenue pour plusieurs résistances de charge normalisées.',
        'Composants idéaux, valeurs normalisées et modèle résistif statique uniquement; aucune manipulation physique.'),
    'telecommunications': (
        'Surcoût de trames',
        'Comparer différents volumes de charge utile avec 4 octets de métadonnées par trame.',
        'Aucun réseau réel: pas de pertes, retransmissions, en-têtes supplémentaires ni délai.'),
    'cybersecurity': (
        'Intersection de droits fictifs',
        'Évaluer les droits effectifs en exigeant deux autorisations explicites dans une matrice abstraite.',
        'Exemple défensif entièrement fictif, sans identifiants, accès réseau ni action sur un système réel.'),
}


def _linear(values, target):
    for index, value in enumerate(values, 1):
        if value == target:
            return index - 1, index
    return None, len(values)


def _binary(values, target):
    lo, hi, comparisons = 0, len(values) - 1, 0
    while lo <= hi:
        mid = (lo + hi) // 2
        comparisons += 1  # one three-way key comparison
        if values[mid] == target:
            return mid, comparisons
        if values[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return None, comparisons


def _ratio(a, b):
    return str(F(a, b)) if b else None


def run(subject, n):
    if not isinstance(subject, str) or subject not in LABS:
        raise ValueError('unknown technology laboratory')
    if type(n) is not int or not 2 <= n <= 32:
        raise ValueError('integer parameter 2..32 required')
    title, method, limitation = LABS[subject]
    rows = []
    if subject == 'computing':
        values = list(range(n))
        for target in range(-1, n + 1):
            li, lc = _linear(values, target)
            bi, bc = _binary(values, target)
            rows.append({'target': target, 'linear_index': li, 'binary_index': bi,
                         'linear_comparisons': lc, 'binary_comparisons': bc})
        result = {'same_results': all(r['linear_index'] == r['binary_index'] for r in rows),
                  'linear_worst': max(r['linear_comparisons'] for r in rows),
                  'binary_worst': max(r['binary_comparisons'] for r in rows)}
    elif subject == 'ai':
        # Each class has n labels; overlapping integer scores induce a tradeoff.
        positives, negatives = range(2, n+2), range(n)
        for threshold in range(n+3):
            tp = sum(s >= threshold for s in positives)
            fp = sum(s >= threshold for s in negatives)
            fn, tn = n-tp, n-fp
            rows.append({'threshold': threshold, 'tp': tp, 'fp': fp, 'fn': fn, 'tn': tn,
                         'precision': _ratio(tp, tp+fp), 'recall': _ratio(tp, n),
                         'f1': _ratio(2*tp, 2*tp+fp+fn),
                         'accuracy': _ratio(tp+tn, 2*n)})
        best = max(F(r['f1']) for r in rows)
        result = {'samples': 2*n, 'best_observed_f1': str(best),
                  'best_thresholds': [r['threshold'] for r in rows if F(r['f1']) == best],
                  'evaluation_scope': 'synthetic_threshold_sweep'}
    elif subject == 'robotics':
        gains = (F(1, 2), F(3, 2), F(2))
        for gain in gains:
            x = F(0)
            for step in range(n+1):
                rows.append({'gain': str(gain), 'step': step, 'position': str(x),
                             'signed_error': str(1-x)})
                if step < n:
                    x += gain*(1-x)
        result = {'final_absolute_errors': {str(k): str(abs((1-k)**n)) for k in gains},
                  'convergence_condition': '0 < K < 2 dans ce modèle'}
    elif subject == 'electronics':
        # R1=R2=1 in normalized units, source voltage 1, load R_L varies.
        for load in range(1, n+1):
            parallel = F(load, 1+load)
            voltage = parallel/(1+parallel)
            rows.append({'normalized_load': load, 'normalized_voltage': str(voltage),
                         'voltage_drop_from_unloaded': str(F(1,2)-voltage)})
        result = {'unloaded_voltage': '1/2', 'final_loaded_voltage': rows[-1]['normalized_voltage']}
    elif subject == 'telecommunications':
        for payload in range(1, n+1):
            total = payload+4
            rows.append({'payload_bytes': payload, 'overhead_bytes': 4, 'total_bytes': total,
                         'useful_fraction': str(F(payload,total))})
        result = {'max_observed_useful_fraction': rows[-1]['useful_fraction'],
                  'scope': 'fixed_abstract_frame'}
    else:
        actions = ('read', 'write', 'delete')
        for index in range(n):
            # Deterministic fictional grants; absent permissions are denied.
            p1 = {a for j,a in enumerate(actions) if index & (1 << j)}
            p2 = {a for j,a in enumerate(actions) if (index//2) & (1 << j)}
            for action in actions:
                first, second = action in p1, action in p2
                rows.append({'fictional_subject': index, 'action': action,
                             'policy_1_allows': first, 'policy_2_allows': second,
                             'allowed': first and second})
        result = {'allowed_count': sum(r['allowed'] for r in rows),
                  'denied_count': sum(not r['allowed'] for r in rows),
                  'default': 'deny'}
    report = {'subject': subject, 'title': title, 'method': method, 'limitation': limitation,
              'parameter': n, 'rows': rows, 'result': result, 'physical_experiment': False,
              'external_access': False, 'independent_reviewed': False, 'mastery_certified': False}
    return {**report, 'sha256': sha(report)}


def coverage():
    expected = {r['discipline'] for r in curriculum()['targets'] if r['family']=='technology'}
    if set(LABS) != expected:
        raise ValueError('technology laboratory curriculum mismatch')
    return {'laboratories': sorted(LABS), 'scope': 'virtual_examples',
            'independent_reviewed': False, 'mastery_certified': False}
