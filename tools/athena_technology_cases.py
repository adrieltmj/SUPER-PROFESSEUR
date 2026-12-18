"""Four bounded interdisciplinary exercises built on ATHENA V3 virtual labs.

All numbers are synthetic. No device, network, external service or model is used.
"""
from fractions import Fraction as F

if __package__:
    from . import athena_technology_labs as labs
    from .athena_universal_mastery import curriculum
    from .logos_code_execution_policy import sha
else:
    import athena_technology_labs as labs
    from athena_universal_mastery import curriculum
    from logos_code_execution_policy import sha


CASES = {
    'edge_classification': {
        'title': 'Classification embarquée et budget de transmission',
        'disciplines': ('ai', 'computing', 'telecommunications'),
        'question': 'Quel seuil maximise F1 sous des contraintes de rappel et de volume transmis ?',
        'method': 'Énumérer tous les seuils, calculer le volume des alertes et filtrer les seuils admissibles. Départager par volume puis seuil croissant.',
        'limitations': 'Scores fictifs; sélection et mesure sur le même lot. Aucun résultat de généralisation, débit réel ou déploiement.'},
    'robot_sensor': {
        'title': 'Mesure chargée et commande robotique virtuelle',
        'disciplines': ('robotics', 'electronics'),
        'question': 'Quel effet une atténuation de mesure a-t-elle sur le suivi dans un modèle scalaire ?',
        'method': 'Calculer la réponse relative du diviseur, puis comparer la commande idéale, la commande non compensée et la compensation exacte de la mesure.',
        'limitations': 'Valeurs normalisées, diviseur idéal, gain fixe et mesure parfaite après compensation; ni délai, bruit, saturation ni matériel réel. Aucune garantie de stabilité physique.'},
    'telemetry_batching': {
        'title': 'Regroupement des mesures et délai de télémétrie',
        'disciplines': ('computing', 'telecommunications', 'robotics'),
        'question': 'Quelle capacité de trame minimise le volume sous une limite d’attente ?',
        'method': 'Énumérer les capacités, compter les trames complètes et partielles, calculer le délai de regroupement et choisir le volume minimal. En cas d’égalité, choisir la capacité minimale.',
        'limitations': 'Échantillons fictifs et réguliers, émission instantanée, vidage de la dernière trame; hors transmission, file, pertes ou temps de mesure réel.'},
    'defensive_audit': {
        'title': 'Périmètre de journalisation défensive',
        'disciplines': ('cybersecurity', 'computing'),
        'question': 'Que perd-on en ne représentant dans un journal fictif que les refus ?',
        'method': 'Réutiliser les décisions de deux politiques abstraites. Comparer le nombre d’enregistrements conservés et leur couverture sur la population de décisions.',
        'limitations': 'Politiques et sujets fictifs, coût fixe par enregistrement, aucune donnée réelle. Le modèle ne recommande pas de réduire la journalisation; obligations de conservation et détection non évaluées.'},
}


def _edge(n):
    source = labs.run('ai', n)
    payload, overhead = 8, 4
    frame_bytes = payload + overhead
    budget = n * frame_bytes
    recall_min = F(3, 4)
    rows = []
    for item in source['rows']:
        alerts = item['tp'] + item['fp']
        volume = frame_bytes * alerts
        eligible = volume <= budget and F(item['recall']) >= recall_min
        rows.append({**item, 'alerts': alerts, 'transmitted_bytes': volume, 'eligible': eligible})
    eligible = [r for r in rows if r['eligible']]
    chosen = min(eligible, key=lambda r: (-F(r['f1']),r['transmitted_bytes'],r['threshold'])) if eligible else None
    return {'alert_payload_bytes':payload, 'frame_overhead_bytes':overhead,
            'budget_bytes':budget,'minimum_recall':str(recall_min)}, rows, {
        'feasible': chosen is not None,
        'selected_threshold': chosen['threshold'] if chosen else None,
        'selected_f1': chosen['f1'] if chosen else None,
        'selected_recall': chosen['recall'] if chosen else None,
        'selected_bytes': chosen['transmitted_bytes'] if chosen else None,
        'selection_on_synthetic_data': True}, [source]


def _robot(n):
    electrical = labs.run('electronics', n)
    motion = labs.run('robotics', n)
    alpha = F(electrical['result']['final_loaded_voltage']) / F(electrical['result']['unloaded_voltage'])
    gain = F(1,2)
    ideal = {r['step']: F(r['position']) for r in motion['rows'] if r['gain'] == str(gain)}
    raw = calibrated = F(0)
    rows = []
    for step in range(n+1):
        measured = alpha*raw
        corrected_measurement = alpha*calibrated/alpha
        rows.append({'step':step,'ideal_position':str(ideal[step]),'raw_position':str(raw),
                     'raw_measurement':str(measured),'calibrated_position':str(calibrated),
                     'raw_absolute_error':str(abs(1-raw)),
                     'calibrated_absolute_error':str(abs(1-calibrated))})
        if step < n:
            raw += gain*(1-measured)
            calibrated += gain*(1-corrected_measurement)
    return {'normalized_load':n, 'measurement_attenuation':str(alpha), 'gain':str(gain),
            'target_position':'1','initial_position':'0'}, rows, {
        'calibrated_matches_ideal':all(r['calibrated_position']==r['ideal_position'] for r in rows),
        'raw_final_absolute_error':rows[-1]['raw_absolute_error'],
        'calibrated_final_absolute_error':rows[-1]['calibrated_absolute_error'],
        'raw_equilibrium_position':str(1/alpha)}, [electrical,motion]


def _telemetry(n):
    framing = labs.run('telecommunications', n)
    overhead = framing['rows'][0]['overhead_bytes']
    sample_bytes, interval_ms, max_wait = 1, 1, 3
    rows = []
    for capacity in range(1,n+1):
        complete, remainder = divmod(n,capacity)
        frames = complete + int(remainder > 0)
        volume = n*sample_bytes + frames*overhead
        wait = (capacity-1)*interval_ms  # at least one full batch, since capacity <= n
        rows.append({'capacity_samples':capacity,'complete_frames':complete,
                     'partial_frame_samples':remainder,'frames':frames,'bytes':volume,
                     'max_batch_wait_ms':wait,'eligible':wait <= max_wait})
    chosen = min((r for r in rows if r['eligible']),key=lambda r:(r['bytes'],r['capacity_samples']))
    return {'sample_count':n,'sample_bytes':sample_bytes,'sample_interval_ms':interval_ms,
            'overhead_bytes_per_frame':overhead,'max_wait_ms':max_wait}, rows, {
        'selected_capacity_samples':chosen['capacity_samples'],'selected_bytes':chosen['bytes'],
        'selected_max_batch_wait_ms':chosen['max_batch_wait_ms'],'unbatched_bytes':rows[0]['bytes'],
        'saved_bytes':rows[0]['bytes']-chosen['bytes']}, [framing]


def _audit(n):
    source = labs.run('cybersecurity', n)
    count = len(source['rows'])
    denied = sum(not r['allowed'] for r in source['rows'])
    allowed = count-denied
    record_bytes = 16
    rows = [
        {'policy':'all_decisions','records':count,'bytes':count*record_bytes,
         'allowed_records':allowed,'denied_records':denied,'decision_coverage':'1'},
        {'policy':'denied_only_hypothetical','records':denied,'bytes':denied*record_bytes,
         'allowed_records':0,'denied_records':denied,'decision_coverage':str(F(denied,count))},
    ]
    return {'decision_count':count,'bytes_per_record':record_bytes}, rows, {
        'allowed_decisions':allowed,'denied_decisions':denied,
        'hypothetical_missing_decisions':allowed,'hypothetical_missing_fraction':str(F(allowed,count)),
        'hypothetical_saved_bytes':allowed*record_bytes,'production_policy_recommended':False}, [source]


_RUN = {'edge_classification':_edge, 'robot_sensor':_robot,
        'telemetry_batching':_telemetry, 'defensive_audit':_audit}


def study(case, n):
    """Return a reproducible educational report for integer n in 2..32."""
    if not isinstance(case,str) or case not in CASES:
        raise ValueError('unknown technology case')
    if type(n) is not int or not 2 <= n <= 32:
        raise ValueError('integer parameter 2..32 required')
    meta = CASES[case]
    assumptions, rows, result, sources = _RUN[case](n)
    report = {'case':case,'parameter':n,'title':meta['title'],
              'disciplines':list(meta['disciplines']),'question':meta['question'],
              'method':meta['method'],'limitations':meta['limitations'],
              'assumptions':assumptions,'rows':rows,'result':result,
              'lab_evidence':[{'subject':p['subject'],'parameter':p['parameter'],'sha256':p['sha256']} for p in sources],
              'physical_experiment':False,'external_access':False,'independent_reviewed':False,
              'mastery_certified':False}
    return {**report,'sha256':sha(report)}


def coverage():
    expected = {r['discipline'] for r in curriculum()['targets'] if r['family']=='technology'}
    included = {d for c in CASES.values() for d in c['disciplines']}
    if included != expected or any(len(c['disciplines']) < 2 for c in CASES.values()):
        raise ValueError('technology case curriculum mismatch')
    return {'cases':sorted(CASES),'disciplines':sorted(included),
            'scope':'synthetic_interdisciplinary_studies','mastery_certified':False}
