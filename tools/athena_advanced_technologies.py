"""Introductory French technology lessons and bounded exercises, not mastery."""
from fractions import Fraction
import random
import re
if __package__:
    from .athena_universal_mastery import curriculum
    from .logos_code_execution_policy import sha
else:
    from athena_universal_mastery import curriculum
    from logos_code_execution_policy import sha


# Title, explanation, formula, question, unit, reference, optional choices.
LESSONS = {
    'computing:1': ('Octets et bits', 'Un octet contient huit bits. La taille brute ne compte pas les métadonnées.', 'bits = 8 × octets', 'Un fichier brut contient {a} octets. Combien de bits ?', 'bits', lambda a,b:8*a, ()),
    'computing:2': ('Algorithme de recherche', 'La recherche linéaire examine les éléments successivement. Une cible absente nécessite de vérifier chaque élément.', 'n comparaisons au pire', 'Une liste contient {a} éléments. Combien de comparaisons pour une recherche linéaire de cible absente ?', 'comparaisons', lambda a,b:a, ()),
    'ai:1': ('Reconnaissance de motifs', 'Un système de reconnaissance associe des entrées à des catégories apprises; il peut se tromper sur des exemples nouveaux.', 'catégorie prédite', 'Un système associe une image à une catégorie. Quelle est sa tâche ?', '', lambda a,b:'Classification', ('Classification','Compression sans perte','Chiffrement')),
    'ai:2': ('Exactitude de classification', 'La proportion de prédictions correctes mesure une performance sur un lot donné, pas la fiabilité universelle.', 'exactitude = correctes/total', 'Sur {total} prédictions, {a} sont correctes. Donne la proportion exacte.', '', lambda a,b:Fraction(a,a+b), ()),
    'robotics:1': ('Transmission par engrenages', 'Deux roues dentées idéales en prise ont des vitesses angulaires de modules inversement proportionnels aux nombres de dents.', 'n₂ = n₁ z₁/z₂', 'Une roue de {a} dents tourne à {b} tr/min et entraîne une roue de {double} dents. Donne le module de la vitesse de sortie.', 'tr/min', lambda a,b:Fraction(b,2), ()),
    'robotics:2': ('Capteur de distance', 'Pour un aller-retour d’onde à vitesse constante, la distance de l’obstacle vaut la moitié du produit vitesse-temps.', 'd = vt/2', 'Une onde simulée se propage à {a} m/s et revient après {b} s. Quelle est la distance de l’obstacle immobile ?', 'm', lambda a,b:Fraction(a*b,2), ()),
    'electronics:1': ('Circuit ouvert', 'Dans le modèle d’un circuit simple avec une source et une lampe fonctionnelles, un interrupteur ouvert empêche le courant permanent.', 'circuit ouvert : I = 0', 'Une lampe et une pile idéales sont en série avec un interrupteur ouvert. Quel est le courant permanent ?', 'A', lambda a,b:0, ()),
    'electronics:2': ('Loi d’Ohm', 'Pour une résistance ohmique idéale, la tension est le produit de la résistance et du courant.', 'U = RI', 'Une résistance idéale de {a} Ω est traversée par {b} A. Calcule la tension.', 'V', lambda a,b:a*b, ()),
    'telecommunications:1': ('Débit binaire', 'Le débit utile constant est le nombre de bits utiles transmis par unité de temps.', 'N = Rt', 'Un canal idéal transmet {a} bits utiles par seconde pendant {b} s. Combien de bits utiles ?', 'bits', lambda a,b:a*b, ()),
    'telecommunications:2': ('Longueur d’onde', 'Dans un milieu uniforme non dispersif, la longueur d’onde est la vitesse de propagation divisée par la fréquence.', 'λ = v/f', 'Une onde se propage à {a} m/s avec une fréquence de {b} Hz. Calcule sa longueur d’onde.', 'm', lambda a,b:Fraction(a,b), ()),
    'cybersecurity:1': ('Hygiène numérique', 'Un gestionnaire de mots de passe aide à créer des secrets distincts. Une authentification multifacteur réduit certains risques, sans les supprimer.', 'secrets distincts + MFA', 'Quelle pratique réduit le risque lié à la réutilisation de mots de passe ?', '', lambda a,b:'Secrets distincts', ('Secrets distincts','Même secret partout','Partage public du secret')),
    'cybersecurity:2': ('Moindre privilège', 'Limiter les permissions au besoin réel réduit les conséquences d’une erreur ou d’une compromission.', 'autorisation minimale nécessaire', 'Un utilisateur doit seulement lire un document. Quelle permission lui attribuer ?', '', lambda a,b:'Lecture seule', ('Lecture seule','Administration complète','Suppression et écriture')),
}


def lesson(target):
    if not isinstance(target,str) or target not in LESSONS:
        raise ValueError('unknown technology target')
    title, explanation, formula, *_ = LESSONS[target]
    return {'target':target,'title':title,'explanation':explanation,'formula':formula,'independent_reviewed':False}


def _exercise(target, seed):
    item = lesson(target)
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('invalid seed')
    rng = random.Random(seed)
    a,b = (rng.randint(2,12) for _ in range(2))
    _,_,_,question,unit,reference,choices = LESSONS[target]
    options = list(choices)
    rng.shuffle(options)
    public = {'target':target,'question':question.format(a=a,b=b,total=a+b,double=2*a),
              'unit':unit,'options':options,'answer_format':'option_exacte' if options else 'nombre_ou_fraction'}
    return {**public,'id':sha(public)}, str(reference(a,b)), item


def exercise(target, seed):
    return _exercise(target,seed)[0]


def grade(target, seed, exercise_id, response, unit):
    public,answer,item = _exercise(target,seed)
    if (exercise_id != public['id'] or not isinstance(response,str) or not 1 <= len(response.strip()) <= 64
            or not isinstance(unit,str) or len(unit)>32):
        raise ValueError('invalid exercise or response')
    value = response.strip()
    if public['options']:
        if value not in public['options']:
            raise ValueError('unknown option')
        correct = value == answer
    else:
        if not re.fullmatch(r'[+-]?[0-9]{1,18}(?:[.,][0-9]{1,18}|/[1-9][0-9]{0,17})?',value):
            raise ValueError('bounded numeric answer required')
        correct = Fraction(value.replace(',','.')) == Fraction(answer)
    return {'passed':correct and unit==public['unit'],'unit_correct':unit==public['unit'],
            'answer':answer,'explanation':item['explanation'],'formula':item['formula'],'mastery_certified':False}


def coverage():
    targets = {r['id'] for r in curriculum()['targets'] if r['family']=='technology'}
    if set(LESSONS) != {t for t in targets if t.endswith((':1',':2'))}:
        raise ValueError('technology curriculum mismatch')
    return {'targets_with_example':sorted(LESSONS),'family_targets':len(targets),
            'independent_reviewed':False,'mastery_certified':False}
