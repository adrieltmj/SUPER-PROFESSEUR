"""Synthetic context transfer rehearsal. No model execution or authorization."""
import hashlib
import json
import re
from collections import Counter
from fractions import Fraction

VERSION = 'v7-transfer-1'
TRAINING_ENABLED = False
CONTEXTS = {
    'flow': [('ink dispenser','doseur d’encre'),('oil pump','pompe à huile'),('irrigation nozzle','buse d’irrigation'),('coolant circuit','circuit de refroidissement')],
    'inventory': [('seed bank','banque de graines'),('tool cabinet','armoire à outils'),('archive room','salle d’archives'),('repair depot','dépôt de réparation')],
    'revenue': [('book fair','foire du livre'),('craft market','marché artisanal'),('concert stand','stand de concert'),('plant nursery','pépinière')],
    'percentage': [('alloy sample','échantillon d’alliage'),('paint mixture','mélange de peinture'),('soil sample','échantillon de sol'),('food mixture','mélange alimentaire')],
}


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def render(family, context, lang, a, b, c, serial, transfer):
    en = lang == 'en'
    if family == 'flow':
        facts = (f'{context} delivers {a} litres every minute. It operates for {b} minutes.' if en else f'{context} délivre {a} litres chaque minute. Son fonctionnement dure {b} minutes.')
        question = 'How many litres are delivered?' if en else 'Combien de litres sont délivrés ?'
        answer = a*b
    elif family == 'inventory':
        facts = (f'{context} initially holds {a} items. It receives {b} and releases {c}.' if en else f'{context} contient initialement {a} objets. Il en reçoit {b} et en retire {c}.')
        question = 'How many items remain?' if en else 'Combien d’objets restent ?'
        answer = a+b-c
    elif family == 'revenue':
        facts = (f'At {context}, {a} units sell for {b} credits each. A fee of {c} credits is deducted.' if en else f'À {context}, {a} unités sont vendues à {b} crédits chacune. Des frais de {c} crédits sont déduits.')
        question = 'What is the net revenue in credits?' if en else 'Quelle est la recette nette en crédits ?'
        answer = a*b-c
    elif family == 'percentage':
        facts = (f'{context} has a mass of {a} grams. Its target component accounts for {b} percent by mass.' if en else f'{context} pèse {a} grammes. Le composant recherché représente {b} pour cent de sa masse.')
        question = 'What is the component mass in grams?' if en else 'Quelle est la masse du composant en grammes ?'
        answer = Fraction(a*b,100)
    else:
        raise ValueError('Unknown family')
    distraction = f'The record number is {serial}.' if en else f'Le numéro du dossier est {serial}.'
    instruction = 'Return only ANSWER: exact integer or fraction.' if en else 'Renvoie uniquement ANSWER: entier ou fraction exacte.'
    body = f'{question} {distraction} {facts}' if transfer else f'{facts} {distraction} {question}'
    return instruction+' '+body, str(answer)


def corpus():
    rows=[]
    for family, contexts in CONTEXTS.items():
        for j, names in enumerate(contexts):
            transfer=j>=2
            for i in range(4):
                a=23+7*i+40*j; b=3+i+5*j; c=2+i; serial=a if i%2 else 900+j*10+i
                for lang,context in zip(('en','fr'),names):
                    prompt, answer=render(family,context,lang,a,b,c,serial,transfer)
                    row=dict(version=VERSION,family=family,context=f'{family}:{j}',language=lang,split='transfer' if transfer else 'train',group=digest([VERSION,family,j,i]),prompt=prompt,answer=answer,chosen='ANSWER: '+answer)
                    row['id']=digest(row); rows.append(row)
    return rows


def grade(row, output):
    if not isinstance(output,str) or len(output)>128:
        return False
    match=re.fullmatch(r'ANSWER: (-?(?:0|[1-9][0-9]{0,29})(?:/[1-9][0-9]{0,29})?)',output.strip())
    return bool(match and Fraction(match[1])==Fraction(row['answer']))


def audit(rows=None):
    rows=corpus() if rows is None else rows
    if rows!=corpus(): raise ValueError('Noncanonical corpus')
    train=[r for r in rows if r['split']=='train']; transfer=[r for r in rows if r['split']=='transfer']
    if (len(train),len(transfer))!=(64,64): raise ValueError('Wrong partition')
    for field in ('group','context','prompt','id'):
        if {r[field] for r in train}&{r[field] for r in transfer}: raise ValueError('Partition overlap')
    if len({r['prompt'] for r in rows})!=128 or set(Counter(r['group'] for r in rows).values())!={2} or not all(grade(r,r['chosen']) for r in rows): raise ValueError('Invalid coverage')
    return dict(corpus_sha256=digest(rows),train_examples=64,transfer_examples=64,groups=64,contexts=16,training_enabled=False,training_performed=False,independent_qualification=False,neural_transfer_verified=False)
