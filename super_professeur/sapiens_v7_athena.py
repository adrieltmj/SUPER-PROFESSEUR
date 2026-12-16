"""ATHENA: deterministic guided practice, separate from neural grading and claims."""
from fractions import Fraction
from .sapiens_indexed import inspect
from .math_tools import rational

FAMILIES = ('flow', 'inventory', 'net_revenue', 'percentage', 'capacity', 'weighted_mean', 'uncertainty')
PHASES = ('diagnostic', 'practice', 'transfer')
MAX_EVENTS = 24


def _exercise(family, seed, phase):
    # Different parameters and contexts across phases; no V7 feedback rows used.
    a, b, c, d = 101+7*seed+11*phase, 3+phase+seed%5, 2+phase, 7+phase
    if family == 'flow':
        q, expr, ans, hint = f'Une conduite débite {a} litres par minute pendant {b} minutes. Quel volume en litres ?', 'N1*N2', a*b, 'Multiplie le débit par la durée.'
    elif family == 'inventory':
        q, expr, ans, hint = f'Une réserve contient {a} pièces, reçoit {b} pièces et en perd {c}. Combien restent ?', 'N1+N2-N3', a+b-c, 'Ajoute les entrées puis soustrais les sorties.'
    elif family == 'net_revenue':
        q, expr, ans, hint = f'Un artisan vend {a} objets à {b} crédits chacun et paie {c} crédits de frais. Quel revenu net ?', 'N1*N2-N3', a*b-c, 'Calcule la recette brute puis retranche les frais.'
    elif family == 'percentage':
        q, expr, ans, hint = f'Un mélange de {a} grammes contient {b} pour cent de sel. Quelle masse de sel en grammes ?', 'N1*N2/100', Fraction(a*b,100), 'Multiplie la masse par le pourcentage puis divise par cent.'
    elif family == 'capacity':
        q, expr, ans, hint = f'Il y a {a} boîtes de capacité {b} unités chacune. On a placé {c} unités. Combien de places restent ?', 'N1*N2-N3', a*b-c, 'Calcule la capacité totale puis retire les places occupées.'
    elif family == 'weighted_mean':
        q, expr, ans, hint = f'Un lot comprend {a} objets de {b} grammes et {c} objets de {d} grammes. Quelle est la masse moyenne en grammes ?', '(N1*N2+N3*N4)/(N1+N3)', Fraction(a*b+c*d,a+c), 'Divise la masse totale par le nombre total d’objets.'
    elif phase != 1:
        return dict(question=f'Un atelier traite {a} dossiers. Combien de minutes au total ?', answer='UNKNOWN', hint='Le temps par dossier est-il indiqué ?', solution='La durée par dossier manque. Aucun total exact ne peut être déduit.')
    else:
        q, expr, ans, hint = f'Un atelier traite {a} dossiers, chacun en {b} minutes, successivement. Combien de minutes au total ?', 'N1*N2', a*b, 'La durée de chaque dossier est connue. Multiplie par leur nombre.'
    checked = inspect(expr, q)
    if checked.get('status') != 'candidate' or checked.get('arithmetic_checked') is not True or rational(checked['answer']) != Fraction(ans):
        raise RuntimeError('curated arithmetic cross-check failed')
    return dict(question=q, answer=str(ans), hint=hint, solution=f'{hint} Expression : {expr}. Résultat exact : {ans}.')


def guided(family, seed, events):
    """Replay declared events; no persistence, model calls or mastery certification."""
    if family not in FAMILIES or type(seed) is not int or not 0 <= seed <= 999:
        raise ValueError('invalid lesson')
    if type(events) is not list or len(events) > MAX_EVENTS:
        raise ValueError('invalid event history')
    phase = attempts = 0
    hinted = False
    outcomes = []
    feedback = 'Essaie sans aide. Donne un entier, une fraction, un décimal exact ou UNKNOWN si nécessaire.'
    solution = None
    for event in events:
        if phase >= len(PHASES) or type(event) is not dict:
            raise ValueError('invalid event or finished lesson')
        ex = _exercise(family, seed, phase)
        action = event.get('action')
        solution = None
        if action == 'attempt' and set(event) == {'action','answer'}:
            raw = event['answer']
            if type(raw) is not str or not raw.strip() or len(raw) > 64:
                raise ValueError('invalid answer')
            raw = raw.strip()
            attempts += 1
            try:
                ok = raw == 'UNKNOWN' if ex['answer'] == 'UNKNOWN' else rational(raw.replace(',', '.')) == rational(ex['answer'])
            except ValueError:
                ok = False
            if not ok:
                feedback = 'Réessaie : vérifie les données, les unités et les opérations. Un indice est disponible.'
                continue
            result = 'first_attempt_unassisted' if attempts == 1 and not hinted else 'correct_after_support_or_retry'
            feedback = 'Correct. Explique pourquoi ta méthode fonctionne avant de poursuivre.'
        elif action == 'hint' and set(event) == {'action'} and not hinted:
            hinted = True
            feedback = ex['hint']
            continue
        elif action == 'reveal' and set(event) == {'action'}:
            result = 'solution_revealed'
            solution = ex['solution']
            feedback = 'Étudie cette méthode, puis reproduis-la sur un autre exercice.'
        else:
            raise ValueError('invalid action')
        outcomes.append(dict(phase=PHASES[phase], result=result, attempts=attempts, hint_used=hinted))
        phase += 1
        attempts = 0
        hinted = False
    current = None if phase == len(PHASES) else _exercise(family, seed, phase)
    return dict(family=family, phase='complete' if current is None else PHASES[phase],
                question=None if current is None else current['question'], feedback=feedback,
                revealed_solution=solution, outcomes=outcomes, attempts_current=attempts,
                hint_used_current=hinted, transfer_signal=bool(len(outcomes)==3 and outcomes[-1]['result']=='first_attempt_unassisted'),
                events_remaining=MAX_EVENTS-len(events), history_source='client_declared',
                mastery_certified=False, neural_alignment_validated=False, model_calls=0,
                next_action='explain_method_in_own_words')
