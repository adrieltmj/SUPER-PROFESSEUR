"""Synthetic bilingual grounding rehearsal; no neural execution."""
import hashlib
import json
import re
from collections import Counter

VERSION = 'v7-grounding-1'
TRAINING_ENABLED = False
FAMILIES = ('inventory', 'flow', 'capacity', 'percentage')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def grade(row, output):
    result = dict(format_correct=False, references_valid=False, selection_correct=False, correct=False)
    if not isinstance(output, str) or len(output) > 128:
        return result
    match = re.fullmatch(r'USE: (N[1-9][0-9]?(?:,N[1-9][0-9]?)*)', output.strip())
    if not match:
        return result
    refs = match[1].split(',')
    result['format_correct'] = True
    result['references_valid'] = len(set(refs)) == len(refs) and set(refs) <= set(row['labels'])
    result['selection_correct'] = result['references_valid'] and set(refs) == set(row['use'])
    result['correct'] = result['selection_correct']
    return result


def corpus():
    rows = []
    for family in FAMILIES:
        for i in range(8):
            a, b, c = 17+i, 3+i, 2+i
            for lang in ('en', 'fr'):
                en = lang == 'en'
                if family == 'inventory':
                    facts = [f'Initial stock: {a}' if en else f'Stock initial : {a}', f'Added: {b}' if en else f'Ajout : {b}', f'Removed: {c}' if en else f'Retrait : {c}']
                    query = 'Which data determine the remaining stock?' if en else 'Quelles données déterminent le stock restant ?'
                elif family == 'flow':
                    facts = [f'Litres per minute: {a}' if en else f'Litres par minute : {a}', f'Duration in minutes: {b}' if en else f'Durée en minutes : {b}']
                    query = 'Which data determine the delivered volume?' if en else 'Quelles données déterminent le volume délivré ?'
                elif family == 'capacity':
                    facts = [f'Number of trays: {a}' if en else f'Nombre de plateaux : {a}', f'Items per tray: {b}' if en else f'Objets par plateau : {b}', f'Occupied slots: {c}' if en else f'Places occupées : {c}']
                    query = 'Which data determine the free slots?' if en else 'Quelles données déterminent les places libres ?'
                else:
                    facts = [f'Total mass: {a}' if en else f'Masse totale : {a}', f'Percentage of pigment: {b}' if en else f'Pourcentage de pigment : {b}']
                    query = 'Which data determine the pigment mass?' if en else 'Quelles données déterminent la masse du pigment ?'
                for variant in (0, 1):
                    distractor = f'Label serial number: {a}' if en else f'Numéro de série : {a}'
                    tagged = [(f, True) for f in facts]
                    tagged.insert(0 if variant == 0 else len(tagged), (distractor, False))
                    labels = [f'N{k+1}' for k in range(len(tagged))]
                    use = [label for label, (_, relevant) in zip(labels, tagged) if relevant]
                    instruction = 'Select only relevant labels. Return USE: N1,N2 (example format only). Do not calculate.' if en else 'Sélectionne seulement les indices utiles. Renvoie USE: N1,N2 (exemple de format seulement). Ne calcule pas.'
                    row = dict(version=VERSION, family=family, language=lang, variant=variant, group=digest([VERSION,family,i]), split='feedback' if i in (2,6) else 'train', labels=labels, use=use, prompt=instruction+' '+query+' '+ '; '.join(label+' = '+fact for label,(fact,_) in zip(labels,tagged)), chosen='USE: '+','.join(use))
                    row['id'] = digest(row)
                    rows.append(row)
    return rows


def audit():
    rows = corpus()
    train = [r for r in rows if r['split']=='train']
    feedback = [r for r in rows if r['split']=='feedback']
    if len(train)!=96 or len(feedback)!=32 or {r['group'] for r in train}&{r['group'] for r in feedback}:
        raise ValueError('Invalid split')
    if len({r['id'] for r in rows})!=128 or len({r['prompt'] for r in rows})!=128 or not all(grade(r,r['chosen'])['correct'] for r in rows):
        raise ValueError('Invalid targets')
    if set(Counter(r['group'] for r in rows).values())!={4}:
        raise ValueError('Missing contrast')
    return dict(version=VERSION, corpus_sha256=digest(rows), train_examples=96, feedback_examples=32, groups=32, training_enabled=TRAINING_ENABLED, training_performed=False, semantic_mastery_verified=False, independent_qualification=False)
