"""Illustrative technology exercises at curriculum levels 3–6, not qualifications."""
from fractions import Fraction as F
import hashlib
import json
import random
import re

# title, explanation, rule, question, unit, reference, choices
ADVANCED = {
    'computing:3': ('Arbres binaires parfaits', 'Un arbre binaire parfait a deux enfants par nœud interne et toutes ses feuilles au même niveau.', 'N = 2^(h+1) − 1', 'Un arbre binaire parfait de hauteur {a} (en arêtes) contient combien de nœuds ?', 'nœuds', lambda a,b:2**(a+1)-1, ()),
    'computing:4': ('Validation logicielle', 'Des tests réussis apportent des preuves limitées aux comportements couverts. Ils ne prouvent pas l’absence de tout défaut.', 'Couverture et propriétés explicites', 'Une suite de tests passe intégralement. Quelle conclusion est justifiée ?', '', lambda a,b:'Les cas testés réussissent', ('Les cas testés réussissent','Tous les défauts sont exclus','Le logiciel est certifié')),
    'computing:5': ('Majorité de répliques', 'Une majorité stricte de n répliques contient floor(n/2)+1 membres. Deux majorités se recoupent, mais cela ne suffit pas à garantir un protocole de consensus correct.', 'q = floor(n/2)+1', 'Un système compte {odd} répliques. Quelle est la taille minimale d’une majorité stricte ?', 'répliques', lambda a,b:a+1, ()),
    'computing:6': ('Expérimentation algorithmique', 'Comparer les algorithmes exige des entrées communes, des conditions contrôlées et des mesures répétées. Un résultat isolé ne suffit pas.', 'Comparer à conditions identiques', 'Pour comparer deux algorithmes, quel protocole limite le biais de mesure ?', '', lambda a,b:'Entrées communes et mesures répétées', ('Entrées communes et mesures répétées','Une seule mesure favorable','Machines différentes sans contrôle')),
    'ai:3': ('Précision positive', 'La précision positive est la fraction des prédictions positives réellement positives. Elle ne mesure pas le rappel.', 'TP/(TP+FP)', 'Un classifieur produit {a} vrais positifs et {b} faux positifs. Calcule sa précision positive.', '', lambda a,b:F(a,a+b), ()),
    'ai:4': ('Score F1', 'F1 est la moyenne harmonique de la précision positive et du rappel. Il ne remplace pas une évaluation des coûts des erreurs.', 'F1 = 2TP/(2TP+FP+FN)', 'Un modèle a {a} vrais positifs, {b} faux positifs et 1 faux négatif. Calcule F1.', '', lambda a,b:F(2*a,2*a+b+1), ()),
    'ai:5': ('Attention neuronale dense', 'Pour une séquence de n positions, une tête d’auto-attention dense associe un score à chaque paire ordonnée de positions. Le nombre de scores ne donne pas à lui seul la mémoire effective.', 'Scores = H × n²', 'Une couche calcule une matrice complète de scores pour chacune de {b} têtes et {a} positions. Combien de scores ?', 'scores', lambda a,b:b*a*a, ()),
    'ai:6': ('Évaluation indépendante', 'Les données de test doivent rester distinctes des données utilisées pour entraîner ou sélectionner le modèle.', 'Réserver le test final', 'Quel choix protège le mieux un test final contre la fuite de données ?', '', lambda a,b:'Ne pas utiliser le test pour régler le modèle', ('Ne pas utiliser le test pour régler le modèle','Entraîner sur les réponses du test','Choisir le modèle selon le test final')),
    'robotics:3': ('Cinématique différentielle', 'Pour un robot différentiel idéal sans glissement, le déplacement curviligne signé du milieu de l’essieu est la moyenne des distances signées des roues.', 's = (s_g+s_d)/2', 'Les roues parcourent {a} m et {b} m en avant. Calcule la longueur parcourue par le milieu de l’essieu dans ce modèle.', 'm', lambda a,b:F(a+b,2), ()),
    'robotics:4': ('Commande proportionnelle', 'Une commande proportionnelle multiplie l’erreur par un gain. Cette loi seule ne garantit pas la stabilité du système.', 'u = Kp × e', 'Dans une simulation normalisée, Kp={a} et e={b}. Calcule u avant saturation.', '', lambda a,b:a*b, ()),
    'robotics:5': ('Autonomie et incertitude', 'Une perception incertaine exige une stratégie de repli appropriée au système et à son environnement; aucune règle unique ne garantit la sécurité.', 'Détecter les limites de perception', 'Dans une simulation, le robot ne peut plus vérifier que sa trajectoire est libre. Quel choix est prudent ?', '', lambda a,b:'Suspendre le mouvement et réévaluer', ('Suspendre le mouvement et réévaluer','Accélérer sans mesure','Ignorer la perte du capteur')),
    'robotics:6': ('Expérience robotique contrôlée', 'Une comparaison de contrôleurs doit documenter les conditions, les perturbations et les échecs, et utiliser plusieurs essais.', 'Conditions communes et répétitions', 'Quel protocole compare deux contrôleurs avec moins de biais ?', '', lambda a,b:'Mêmes scénarios et échecs documentés', ('Mêmes scénarios et échecs documentés','Effacer les essais échoués','Un scénario différent par contrôleur')),
    'electronics:3': ('Diviseur de tension', 'Deux résistances en série sans charge externe divisent une tension idéale proportionnellement à leurs résistances.', 'U2 = U × R2/(R1+R2)', 'Une source idéale de 10 V alimente R1={a} Ω et R2={b} Ω en série, sans charge. Calcule la tension aux bornes de R2.', 'V', lambda a,b:F(10*b,a+b), ()),
    'electronics:4': ('Convertisseur analogique-numérique', 'Un convertisseur idéal de n bits possède 2^n codes. Cela ne garantit pas une précision effective de n bits.', 'Codes = 2^n', 'Combien de codes distincts possède un convertisseur idéal de {a} bits ?', 'codes', lambda a,b:2**a, ()),
    'electronics:5': ('Retard de propagation', 'Le retard d’une ligne uniforme est proportionnel à sa longueur lorsque le retard par unité de longueur est constant.', 't = longueur × retard linéique', 'Une ligne idéale de {a} m a un retard de {b} ns/m. Calcule le retard total.', 'ns', lambda a,b:a*b, ()),
    'electronics:6': ('Budget d’erreur borné', 'Pour une somme de deux mesures dont les erreurs absolues sont bornées, la somme des bornes fournit une borne prudente, sans hypothèse d’indépendance.', '|e1+e2| ≤ B1+B2', 'Deux mesures additionnées ont des erreurs absolues bornées à {a} mV et {b} mV. Donne la borne maximale prudente.', 'mV', lambda a,b:a+b, ()),
    'telecommunications:3': ('Échantillonnage', 'Pour un signal de bande de base idéal limité en fréquence, échantillonner strictement au-dessus du double de la fréquence maximale permet la reconstruction idéale sous les hypothèses du théorème.', 'fs > 2 fmax', 'La fréquence maximale du signal est {a} Hz. Quelle est la borne inférieure stricte du débit d’échantillonnage (à dépasser) ?', 'Hz', lambda a,b:2*a, ()),
    'telecommunications:4': ('Efficacité utile', 'La part utile des données transmises est la charge utile divisée par le total, en comptant ici uniquement la charge et les métadonnées.', 'η = utile/(utile+surcoût)', 'Une trame contient {a} octets utiles et {b} octets de métadonnées. Calcule la fraction utile.', '', lambda a,b:F(a,a+b), ()),
    'telecommunications:5': ('Propagation en espace libre', 'En champ lointain idéal, à gains et fréquence constants, la puissance reçue varie comme l’inverse du carré de la distance.', 'P2/P1 = (d1/d2)²', 'Dans ce modèle, la distance est multipliée par {a}. Quel est le rapport P2/P1 ?', '', lambda a,b:F(1,a*a), ()),
    'telecommunications:6': ('Mesures de communication', 'Une expérience comparative doit tenir compte des conditions radio, de la charge et de la variabilité des mesures.', 'Contrôler les conditions de mesure', 'Quel protocole compare deux configurations de réseau ?', '', lambda a,b:'Charge comparable et mesures répétées', ('Charge comparable et mesures répétées','Comparer seulement les meilleurs débits','Changer toutes les conditions simultanément')),
    'cybersecurity:3': ('Refus par défaut', 'Une politique de refus par défaut n’autorise que les actions explicitement permises. Elle doit être correctement appliquée et auditée.', 'Autorisation explicite nécessaire', 'Une action n’est couverte par aucune autorisation. Que décide une politique de refus par défaut ?', '', lambda a,b:'Refuser', ('Refuser','Autoriser','Donner les droits administrateur')),
    'cybersecurity:4': ('Couverture d’audit défensif', 'La fraction de contrôles vérifiés mesure une couverture de l’audit, pas la sécurité effective des systèmes.', 'Couverture = vérifiés/total', 'Un audit a vérifié {a} contrôles et en laisse {b} à vérifier. Calcule la couverture.', '', lambda a,b:F(a,a+b), ()),
    'cybersecurity:5': ('Composition de politiques', 'Si deux politiques doivent autoriser une opération, les droits effectifs sont l’intersection de leurs ensembles d’autorisations.', 'A effectif = A1 ∩ A2', 'Une politique permet lecture et écriture; une seconde permet seulement lecture. Les deux sont obligatoires. Quel droit subsiste ?', '', lambda a,b:'Lecture seule', ('Lecture seule','Écriture seule','Lecture et écriture')),
    'cybersecurity:6': ('Recherche défensive responsable', 'Une évaluation de sécurité doit rester dans le périmètre autorisé, isoler les données sensibles et documenter ses limites.', 'Autorisation et périmètre vérifiables', 'Avant une expérience de sécurité sur un système tiers, quelle condition est indispensable ?', '', lambda a,b:'Autorisation explicite et périmètre défini', ('Autorisation explicite et périmètre défini','Accès public supposé suffisant','Absence de surveillance')),
}


def lesson(target):
    if not isinstance(target,str) or target not in ADVANCED:
        raise ValueError('unknown advanced technology target')
    title, explanation, rule, *_ = ADVANCED[target]
    return {'target':target,'title':title,'explanation':explanation,'formula':rule,'independent_reviewed':False}


def _exercise(target, seed):
    item = lesson(target)
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('invalid seed')
    rng = random.Random(seed)
    a,b = (rng.randint(2,12) for _ in range(2))
    _,_,_,question,unit,reference,choices = ADVANCED[target]
    options = list(choices)
    rng.shuffle(options)
    public = {'target':target,'question':question.format(a=a,b=b,odd=2*a+1),'unit':unit,
              'options':options,'answer_format':'option_exacte' if options else 'nombre_ou_fraction'}
    digest = hashlib.sha256(json.dumps(public,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    return {**public,'id':digest},str(reference(a,b)),item


def exercise(target, seed):
    return _exercise(target,seed)[0]


def grade(target, seed, exercise_id, response, unit):
    p,answer,item = _exercise(target,seed)
    if (exercise_id != p['id'] or not isinstance(response,str) or not 1 <= len(response.strip()) <= 64
            or not isinstance(unit,str) or len(unit)>32):
        raise ValueError('invalid exercise or response')
    value = response.strip()
    if p['options']:
        if value not in p['options']:
            raise ValueError('unknown option')
        correct = value==answer
    else:
        if not re.fullmatch(r'[+-]?[0-9]{1,18}(?:[.,][0-9]{1,18}|/[1-9][0-9]{0,17})?',value):
            raise ValueError('bounded numeric answer required')
        correct = F(value.replace(',','.'))==F(answer)
    return {'passed':correct and unit==p['unit'],'unit_correct':unit==p['unit'],'answer':answer,
            'explanation':item['explanation'],'formula':item['formula'],'mastery_certified':False}


def coverage():
    return {'targets_with_example':sorted(ADVANCED),'independent_reviewed':False,'mastery_certified':False}
