"""Synthetic uncertainty rehearsal; no neural execution or authorization."""
import hashlib
import json
import re
from collections import Counter
from fractions import Fraction

VERSION = 'v7-uncertainty-1'
TRAINING_ENABLED = False
TASKS = (
    ('flow', 'RATE', 'DURATION', 'débit', 'durée', 'volume livré', 'delivered volume'),
    ('revenue', 'QUANTITY', 'PRICE', 'quantité', 'prix unitaire', 'recette brute', 'gross revenue'),
    ('capacity', 'CONTAINERS', 'SLOTS', 'contenants', 'places par contenant', 'capacité totale', 'total capacity'),
    ('area', 'LENGTH', 'WIDTH', 'longueur', 'largeur', 'aire du rectangle', 'rectangle area'),
)
PATTERN = re.compile(r'(SOLVABLE|UNKNOWN|CONFLICT): (-?(?:0|[1-9][0-9]{0,29})(?:/[1-9][0-9]{0,29})?|[A-Z_]{1,24})', re.ASCII)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def grade(row, output):
    result = dict(format_correct=False, status_correct=False, detail_correct=False, correct=False)
    if not isinstance(output, str) or len(output) > 128:
        return result
    match = PATTERN.fullmatch(output.strip())
    if not match:
        return result
    status, detail = match.groups()
    if status == 'SOLVABLE':
        try:
            value = Fraction(detail)
        except (ValueError, ZeroDivisionError):
            return result
    elif detail not in row['fields']:
        return result
    result['format_correct'] = True
    result['status_correct'] = status == row['status']
    if result['status_correct']:
        result['detail_correct'] = (value == Fraction(row['detail'])) if status == 'SOLVABLE' else detail == row['detail']
    result['correct'] = result['status_correct'] and result['detail_correct']
    return result


def corpus():
    rows = []
    for family, first, second, fr_a, fr_b, fr_goal, en_goal in TASKS:
        for i in range(8):
            a, b = 12+i, 3+i
            for lang in ('en', 'fr'):
                en = lang == 'en'
                for variant in ('complete', 'missing', 'conflict', 'distractor'):
                    # Rotate the missing/conflicting field across seeds.
                    keys = (first, second)
                    vals = (a, b)
                    labels = (first.lower(), second.lower()) if en else (fr_a, fr_b)
                    affected = i % 2
                    facts = []
                    for j, (key, val, label) in enumerate(zip(keys, vals, labels)):
                        if variant == 'missing' and j == affected:
                            continue
                        facts.append(f'{key} ({label}) = {val}')
                        if variant == 'conflict' and j == affected:
                            facts.append(f'{key} ({label}) = {val+1}')
                    if variant == 'distractor':
                        facts.insert(i % 3, f'SERIAL = {b}')
                    status = {'missing':'UNKNOWN', 'conflict':'CONFLICT'}.get(variant, 'SOLVABLE')
                    detail = str(a*b) if status == 'SOLVABLE' else keys[affected]
                    instruction = ('Use only the stated facts. All measurements refer to the same object and instant; the serial number is irrelevant. Return exactly one line: SOLVABLE: exact result, UNKNOWN: missing field, or CONFLICT: inconsistent field.' if en else 'Utilise uniquement les faits donnés. Toutes les mesures concernent le même objet au même instant ; le numéro de série est inutile. Renvoie une ligne : SOLVABLE: résultat exact, UNKNOWN: champ manquant, ou CONFLICT: champ contradictoire.')
                    goal = en_goal if en else fr_goal
                    row = dict(version=VERSION, family=family, language=lang, variant=variant, group=digest([VERSION,family,i]), split='feedback' if i in (2,5) else 'train', fields=list(keys), status=status, detail=detail, prompt=instruction+' '+goal+'. '+ '; '.join(facts)+'.', chosen=status+': '+detail)
                    row['id'] = digest(row)
                    rows.append(row)
    return rows


def audit():
    rows = corpus()
    train = [r for r in rows if r['split']=='train']
    feedback = [r for r in rows if r['split']=='feedback']
    if (len(rows),len(train),len(feedback)) != (256,192,64) or {r['group'] for r in train}&{r['group'] for r in feedback}:
        raise ValueError('Invalid split')
    if len({r['id'] for r in rows})!=256 or len({r['prompt'] for r in rows})!=256 or set(Counter(r['group'] for r in rows).values())!={8} or not all(grade(r,r['chosen'])['correct'] for r in rows):
        raise ValueError('Invalid coverage or targets')
    return dict(version=VERSION, corpus_sha256=digest(rows), train_examples=len(train), feedback_examples=len(feedback), groups=32, feedback_status_counts=dict(Counter(r['status'] for r in feedback)), training_enabled=TRAINING_ENABLED, training_performed=False, neural_mastery_verified=False, independent_qualification=False)
