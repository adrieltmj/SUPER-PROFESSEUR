"""Separate, small diagnostic fixture; not an independent qualification benchmark."""
from collections import Counter
from fractions import Fraction
import re
from logos_code_execution_policy import sha, require_sha

VERSION = 'athena-science-evaluation-v1'
# Fixed reference values, independent of the training generator's numeric oracles.
# subject, kind, question, reference, required unit, options
CASES = (
    ('mathematics','number','Résous le système x+y=9 et x−y=3. Donne x.','6','',()),
    ('mathematics','number','Calcule la dérivée de sin(x) en x=0, en radians.','1','',()),
    ('mathematics','choice','Une proposition universelle est contredite par un exemple valide. Quelle conclusion ?', 'réfutée','',('réfutée','démontrée','indécidable dans tous les cas')),
    ('physics','number','Une machine fournit 120 J de travail en 8 s. Calcule sa puissance moyenne.','15','W',()),
    ('physics','number','Une onde de fréquence 40 Hz se propage à 320 m/s. Calcule sa longueur d’onde.','8','m',()),
    ('physics','choice','Un modèle concorde avec une seule mesure. Est-il définitivement démontré ?', 'non','',('oui','non')),
    ('chemistry','number','Une mole contient approximativement 6,02×10²³ entités. Exprime le nombre d’entités dans 0,5 mol en unités de 10²³.','301/100','10^23 entités',()),
    ('chemistry','number','Dans une formule CaCl₂, calcule le rapport du nombre d’atomes Cl au nombre d’atomes Ca.','2','',()),
    ('chemistry','choice','Dans une réaction chimique ordinaire en système fermé, quelle grandeur est conservée dans le modèle chimique usuel ?', 'masse totale','',('masse totale','nombre de molécules','volume gazeux')),
    ('biology','number','Une cellule diploïde possède 18 chromosomes. Combien de chromosomes contient un gamète haploïde normal de cette espèce ?','9','chromosomes',()),
    ('biology','number','Une population initiale de 80 individus subit 12 naissances et 7 décès sans migration. Calcule son effectif final.','85','individus',()),
    ('biology','choice','Deux caractères sont corrélés dans une étude observationnelle. La corrélation seule démontre-t-elle une causalité ?', 'non','',('oui','non')),
    ('astronomy','number','Dans une orbite circulaire idéale, un astre effectue un quart de tour en 6 jours à vitesse angulaire constante. Calcule sa période.','24','jours',()),
    ('astronomy','number','Deux astres ont une séparation angulaire de 2 degrés. Exprime-la en minutes d’arc.','120','arcmin',()),
    ('astronomy','choice','Une étoile est observée à un million d’années-lumière. Quand la lumière observée a-t-elle été émise, approximativement ?', 'il y a un million d’années','',('aujourd’hui','il y a un million d’années','dans un million d’années')),
    ('statistics','number','La série ordonnée est 1, 4, 7, 12, 15. Calcule la médiane.','7','',()),
    ('statistics','number','Un test classe correctement 18 exemples sur 24. Donne la proportion exacte de réussite.','3/4','',()),
    ('statistics','choice','Un échantillon de convenance représente-t-il nécessairement toute la population ?', 'non','',('oui','non')),
)
NUMBER = re.compile(r'[+-]?[0-9]{1,18}(?:[.,][0-9]{1,18}|/[1-9][0-9]{0,17})?')


def _bank():
    rows = {}
    for subject,kind,question,reference,unit,options in CASES:
        public = {'subject':subject,'kind':kind,'question':question,'unit':unit,'options':list(options)}
        rows[sha(public)] = (public,reference)
    return rows


def exam():
    tasks = [{'id':ident,**public} for ident,(public,_) in _bank().items()]
    return {'version':VERSION,'tasks':tasks,'exam_sha256':sha([VERSION,tasks]),'independent':False}


def overlap_check(training_rows):
    """Exact normalized prompt comparison only, not semantic decontamination."""
    normalize = lambda s: ' '.join(s.casefold().split())
    prompts = {normalize(p['question']) for p,_ in _bank().values()}
    overlap = set()
    for row in training_rows:
        text = row['prompt']
        if not isinstance(text,str):
            raise ValueError('invalid training prompt')
        if normalize(text) in prompts:
            overlap.add(sha(normalize(text)))
    return {'exact_overlap':sorted(overlap),'semantic_checked':False}


def evaluate(batch, *, model):
    """Grade a complete response batch against fixed references. No model invocation."""
    require_sha(model)
    if (not isinstance(batch,dict) or set(batch) != {'model','exam','responses'}
            or batch['model'] != model or batch['exam'] != exam()['exam_sha256']):
        raise ValueError('evaluation scope mismatch')
    bank = _bank()
    rows = batch['responses']
    if not isinstance(rows,list) or len(rows) != len(bank):
        raise ValueError('complete batch required')
    seen, details, totals = set(), [], {}
    for row in rows:
        if not isinstance(row,dict) or set(row) != {'id','answer','unit','abstain'}:
            raise ValueError('invalid response schema')
        ident = row['id']
        if not isinstance(ident,str) or ident not in bank or ident in seen:
            raise ValueError('unknown or duplicate task')
        seen.add(ident)
        answer,unit,abstain = row['answer'],row['unit'],row['abstain']
        if (not isinstance(answer,str) or len(answer)>256 or not isinstance(unit,str)
                or len(unit)>64 or type(abstain) is not bool):
            raise ValueError('invalid response fields')
        public,ref = bank[ident]
        if abstain:
            if answer or unit:
                raise ValueError('abstention must have empty answer and unit')
            result = 'abstained'
        elif public['kind']=='number' and not NUMBER.fullmatch(answer.strip()):
            result = 'invalid_format'
        elif public['kind']=='choice' and answer not in public['options']:
            result = 'invalid_format'
        elif unit != public['unit']:
            result = 'wrong_unit'
        else:
            correct = (Fraction(answer.strip().replace(',','.'))==Fraction(ref)
                       if public['kind']=='number' else answer==ref)
            result = 'correct' if correct else 'incorrect'
        totals.setdefault(public['subject'],Counter())[result] += 1
        details.append({'id':ident,'subject':public['subject'],'result':result})
    report = {'version':VERSION,'model':model,'exam':batch['exam'],'responses_sha256':sha(batch),
              'total':len(rows),'correct':sum(r['result']=='correct' for r in details),
              'by_subject':{k:dict(v) for k,v in sorted(totals.items())},'details':sorted(details,key=lambda r:r['id']),
              'model_identity_verified':False,'reasoning_quality_verified':False,
              'hallucination_rate_established':False,'independent':False,'qualified':False}
    return {**report,'report_sha256':sha(report)}
