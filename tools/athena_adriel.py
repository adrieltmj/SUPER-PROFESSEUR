"""ADRIEL. python tools/athena_adriel.py [--experiment | --test | --quiz civil:1 | --questions | --score replies.json | --review sources.json]
Replies are a JSON object mapping question IDs to exact strings, units separate
in prompts. Review input is a list of {target, source, text} records.
"""
import argparse
import json
import random
from pathlib import Path
from fractions import Fraction
import athena_advanced_technologies as tech
from athena_science_corpus import generate
from athena_universal_mastery import curriculum
from logos_code_execution_policy import sha

# Each pair contrasts two concepts through concrete cases.
DATA = """civil:1|Une structure transmet les charges aux appuis.|Élément vertical soutenant une poutre|poteau|Élément horizontal franchissant une ouverture|linteau
mechanical:1|Une machine simple peut modifier la direction ou l’intensité d’une force.|Barre pivotant sur un appui|levier|Roue à gorge guidant une corde|poulie
electrical:1|On distingue les matériaux selon la facilité de déplacement des charges dans les conditions usuelles.|Cuivre|conducteur|Verre sec|isolant
industrial:1|Un processus transforme des entrées en sorties. On fixe d’abord les limites de l’atelier.|Papier reçu par une imprimerie|entrée|Livre livré par cette imprimerie|sortie
architecture:1|Un plan représente une coupe horizontale. Une façade montre une face extérieure.|Répartition des pièces vue de dessus|plan|Aspect extérieur de face|façade
energy:1|On nomme une source selon le phénomène naturel exploité.|Rayonnement du Soleil|solaire|Mouvement du vent|éolien
medicine:1|Un symptôme est ressenti. Une mesure instrumentale donne une observation chiffrée.|Sensation de fatigue rapportée|symptôme|Température lue au thermomètre|mesure
pharmacy:2|Dans une formulation, les composants ont des fonctions différentes.|Composant responsable de l’effet thérapeutique recherché|principe actif|Composant servant uniquement à donner une couleur|excipient
agronomy:1|Les racines absorbent de l’eau et les feuilles vertes captent la lumière.|Organe souterrain d’absorption du blé|racine|Organe plat et vert du blé captant la lumière|feuille
geology:1|Une roche peut réunir plusieurs minéraux. Un minéral a une structure et une composition caractéristiques.|Granite composé de quartz et de feldspaths|roche|Cristal de quartz|minéral
ecology:1|Un habitat fournit les conditions de vie d’une espèce. On le décrit à son échelle.|Milieu d’un poisson de lac|aquatique|Milieu d’une fourmi du désert sur le sable|terrestre
anatomy:1|Le coude relie le bras à l’avant-bras. Le genou relie la cuisse à la jambe.|Articulation entre épaule et poignet|coude|Articulation entre hanche et cheville|genou
philosophy:2|Une prémisse soutient une conclusion. Repère ce que l’auteur veut établir.|Dans « il pleut donc le sol reçoit de l’eau », rôle de « il pleut »|prémisse|Dans « il gèle donc il fait froid », rôle de « il fait froid »|conclusion
psychology:1|Retrouver une information sans support et identifier un élément déjà vu mobilisent la mémoire différemment.|Réciter de mémoire une liste sans indice|rappel libre|Identifier un mot déjà vu parmi cinq propositions|reconnaissance
history:2|La nature d’une source dépend de la question historique. Ici on étudie une expédition.|Carnet original tenu par un participant pendant le voyage|source primaire|Synthèse ultérieure comparant les carnets|source secondaire
geography:1|Les coordonnées angulaires se mesurent à partir de l’équateur ou du méridien d’origine.|Position à 12° sud|latitude|Position à 27° est|longitude
sociology:1|Une communauté peut établir des attentes et réagir à leur respect ou à leur violation.|Règle de prise de parole à tour de rôle|norme|Avertissement pour interruption|sanction
linguistics:2|Le sujet commande l’accord du verbe conjugué. Change le nombre pour le vérifier.|Fonction de « les élèves » dans « Les élèves lisent »|sujet|Nature de « lisent » dans cette phrase|verbe
economics:1|Un échange peut porter sur un objet matériel ou sur une prestation.|Cahier vendu|bien|Cours de dessin dispensé|service
finance:1|Un budget distingue les flux qui augmentent et diminuent la trésorerie.|Salaire encaissé|entrée|Loyer payé|sortie
law:1|Une règle peut autoriser une action ou l’imposer. Lis le verbe du règlement fictif.|« Chaque membre peut proposer une idée »|permission|« Chaque membre doit signer la feuille »|obligation
management:2|La planification distingue les tâches réalisables indépendamment des tâches liées par un préalable.|Imprimer la version finale après validation obligatoire|dépendance|Deux traductions indépendantes par deux équipes disponibles|parallélisme possible
accounting:1|Pour un atelier, les ventes constituent des produits et les consommations de la période des charges.|Vente habituelle de meubles fabriqués|produit|Électricité consommée par l’atelier|charge
entrepreneurship:1|Décris le problème vécu avant de choisir une manière de le résoudre.|Pouvoir lire le soir sans réseau électrique|besoin|Lampe solaire proposée pour lire|solution
computing:3|Une pile retire le dernier élément ajouté. Une file FIFO retire le premier.|Après insertion de A puis B, B sort en premier|pile|Après insertion de A puis B, A sort en premier|file FIFO
ai:3|Le type de signal disponible guide le choix de la méthode.|Prédire des classes à partir d’exemples étiquetés|supervisé|Regrouper par similarité sans étiquette|non supervisé
robotics:3|La cinématique relie positions articulaires et pose de l’outil.|Calculer la pose à partir des angles|directe|Chercher des angles pour une pose donnée|inverse
electronics:3|On distingue les représentations continues et les représentations à niveaux discrets.|Tension variant continûment pour représenter un son|analogique|Suite de mots binaires codant ce son|numérique
telecommunications:3|Échantillonner discrétise le temps. Quantifier discrétise les amplitudes.|Relever une valeur chaque milliseconde|échantillonnage|Arrondir chaque valeur à un niveau parmi 256|quantification
cybersecurity:3|Séparer identité et droits permet de vérifier chaque décision d’accès.|Vérifier l’identité déclarée|authentification|Décider si ce compte peut lire une fiche|autorisation"""

TARGETS = {r['id']: r for r in curriculum()['targets']}
PAIRS = {t: fields for t, *fields in (line.split('|') for line in DATA.splitlines())}


def bank(seed=0):
    rng = random.Random(seed)
    for t, (note, q, a, other, b) in PAIRS.items():
        for question, answer in [(q, a), (other, b)]:
            options = [a, b]
            rng.shuffle(options)
            yield t, question, options, '', answer, note
    for t in tech.LESSONS:
        item, answer, lesson = tech._exercise(t, seed)
        yield t, item['question'], item['options'], item['unit'], answer, lesson['explanation']
    seen = set()
    for row in generate()['train']:
        if row['target'] not in seen:
            seen.add(row['target'])
            yield row['target'], row['prompt'], [], row['unit'], row['expected'], row['answer']


def questions(seed=0):
    for t, q, options, unit, answer, note in bank(seed):
        public = dict(target=t, question=q, options=options, unit=unit)
        yield dict(public, id=sha(public)), answer, note


def correct(value, answer, options):
    if not isinstance(value, str) or len(value) > 128:
        return False
    if options:
        return value.strip().casefold() == answer.casefold()
    import re
    if not re.fullmatch(r'-?[0-9]{1,24}(?:[.,][0-9]{1,24}|/[1-9][0-9]{0,23})?', value.strip()):
        return False
    return Fraction(value.replace(',', '.')) == Fraction(answer)


def score(replies):
    rows = list(questions())
    if type(replies) is not dict or replies.keys() - {p['id'] for p, _, _ in rows}:
        raise ValueError('Réponses ou identifiants inconnus')
    failed = [p['id'] for p, a, _ in rows if not correct(replies.get(p['id']), a, p['options'])]
    return dict(total=len(rows), passed=len(rows)-len(failed), missing=len(rows)-len(replies),
                failed=failed, practice_only=True, mastery_certified=False)


def review(records):
    """Quarantine local candidates. Never execute content or promote it automatically."""
    pending = {}
    if type(records) is not list:
        raise ValueError('Liste attendue')
    for r in records:
        if (type(r) is not dict or set(r) != {'target','source','text'}
                or not all(isinstance(v,str) and 0 < len(v.strip()) <= 12000 for v in r.values())
                or r['target'] not in TARGETS):
            raise ValueError('Ressource invalide')
        key = sha([r['target'], ' '.join(r['text'].split())])
        item = pending.setdefault(key, dict(target=r['target'], text=r['text'], sources=[], status='à vérifier'))
        if r['source'] not in item['sources']:
            item['sources'].append(r['source'])
    return pending


def quiz(target):
    rows = [(p,a,n) for p,a,n in questions() if p['target']==target]
    if not rows:
        raise ValueError('Cible sans exercice disponible')
    for p,a,n in rows:
        print(p['question'], *p['options'], p['unit'], sep='  ')
        for attempt in range(2):
            if correct(input('Réponse sans unité > '), a, p['options']):
                print('Correct.', n)
                break
            print(n if not attempt else 'Réponse attendue : '+a)


def summary():
    covered = {p['target'] for p,_,_ in questions()}
    return dict(targets=len(TARGETS), covered=sorted(covered), remaining=len(TARGETS)-len(covered),
                disciplines=len({TARGETS[t]['discipline'] for t in covered}), mastery_certified=False)


def test():
    assert len(PAIRS)==30 and summary()['disciplines']==36
    for seed in range(10):
        rows = list(questions(seed))
        assert len(rows)==len({p['id'] for p,_,_ in rows})
        for p,a,n in rows:
            assert n and p['target'] in TARGETS and correct(a,a,p['options'])
            assert not correct('',a,p['options'])
            if p['options']:
                assert a in p['options'] and sum(correct(x,a,p['options']) for x in p['options'])==1
    answers = {p['id']:a for p,a,_ in questions()}
    assert score(answers)['passed']==len(answers) and score({})['passed']==0
    r = dict(target='civil:1', source='A', text='Exemple')
    assert next(iter(review([r,dict(r,source='B')]).values()))['sources']==['A','B']
    for fn,arg in [(review,[dict(r,target='?')]),(score,{'?':'a'})]:
        try:
            fn(arg)
        except ValueError:
            continue
        raise AssertionError('Entrée invalide acceptée')
    return dict(seeds=10, questions=len(answers), **summary())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    for flag in ('test','questions','experiment'):
        group.add_argument('--'+flag, action='store_true')
    for flag in ('quiz','score','review'):
        group.add_argument('--'+flag)
    args = parser.parse_args()
    if args.experiment:
        print("Expérience virtuelle. À distance fixe de 120 m, que devient la durée si la vitesse double ?")
        prediction = input("Prévision pour 6 m/s en secondes, sachant que 3 m/s donne 40 s > ")
        for speed in (3, 6, 12):
            print(speed, 'm/s →', 120 // speed, 's')
        print('Prévision correcte.' if correct(prediction, '20', []) else 'Reprends le calcul avec 120 ÷ 6.')
        print('À distance fixe, t = d/v. Doubler la vitesse constante divise la durée par deux.')
    elif args.quiz:
        quiz(args.quiz)
    else:
        if args.test:
            result = test()
        elif args.questions:
            result = [p for p,_,_ in questions()]
        elif args.score or args.review:
            data = json.loads(Path(args.score or args.review).read_text(encoding='utf8'))
            result = score(data) if args.score else review(data)
        else:
            result = summary()
        print(json.dumps(result, ensure_ascii=False, indent=2))
