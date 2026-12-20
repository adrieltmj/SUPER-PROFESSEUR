"""Five bounded French revision prompts per technology target, not unseen exams."""
from fractions import Fraction as F
import random
import re

if __package__:
    from .athena_technology_tutor import TRANSFER
    from .logos_code_execution_policy import sha
else:
    from athena_technology_tutor import TRANSFER
    from logos_code_execution_policy import sha

COUNT=5
NUMERIC=re.compile(r'[+-]?[0-9]{1,18}(?:[.,][0-9]{1,18}|/[1-9][0-9]{0,17})?')
# Template, unit, exact reference. a=23,26,29,32,35; b=3..7; c=2..6.
CALCULATIONS={
    'computing:1':('Un relevé contient exactement {a} octets utiles. Combien de bits utiles contient-il ?','bits',lambda a,b,c:8*a),
    'computing:2':('Un tableau de {a} entrées non triées est parcouru linéairement; la cible est à la dernière case. Combien de comparaisons de clés ?','comparaisons',lambda a,b,c:a),
    'computing:3':('Un arbre binaire parfait a {b} niveaux, en comptant la racine. Combien de nœuds au total ?','nœuds',lambda a,b,c:2**b-1),
    'computing:5':('La moitié d’un ensemble de répliques vaut {a}. Combien de répliques faut-il au minimum pour une majorité stricte ?','répliques',lambda a,b,c:a+1),
    'ai:2':('Sur {total} exemples, un système en classe {a} correctement et {b} incorrectement. Donne son exactitude sous forme de fraction.','',lambda a,b,c:F(a,a+b)),
    'ai:3':('Dans un lot fictif de résultats positifs, {a} sont vrais et {b} sont faux. Quelle fraction des résultats positifs est vraie ?','',lambda a,b,c:F(a,a+b)),
    'ai:4':('Sur un jeu synthétique, TP={a}, FP={b}, FN={c}. Calcule le score F1 positif.','',lambda a,b,c:F(2*a,2*a+b+c)),
    'ai:5':('Une couche fictive calcule une grille complète {a} par {a} pour chacune de {b} têtes. Combien de scores au total ?','scores',lambda a,b,c:b*a*a),
    'robotics:1':('Dans un engrenage idéal, la roue motrice a {a} dents et tourne à {b} tr/min. La roue entraînée a trois fois plus de dents. Quel est le module de sa vitesse ?','tr/min',lambda a,b,c:F(b,3)),
    'robotics:2':('Un écho simulé fait un aller-retour en {b} s à vitesse constante {a} m/s. Donne la distance de la cible immobile.','m',lambda a,b,c:F(a*b,2)),
    'robotics:3':('Dans un modèle sans glissement, les roues d’un robot avancent de {a} m et {b} m. Quelle distance curviligne parcourt le milieu de l’essieu ?','m',lambda a,b,c:F(a+b,2)),
    'robotics:4':('Une loi de commande normalisée multiplie le gain {a} par une erreur de -{b}. Donne sa sortie avant saturation.','',lambda a,b,c:-a*b),
    'electronics:2':('Une résistance idéale de {b} Ω présente une tension de {a} V. Calcule le courant selon la loi d’Ohm.','A',lambda a,b,c:F(a,b)),
    'electronics:3':('Un circuit idéal non chargé divise {a} V entre {b} Ω puis {c} Ω en série. Donne la tension sur la seconde résistance.','V',lambda a,b,c:F(a*c,b+c)),
    'electronics:4':('Un convertisseur idéal code chaque valeur par {b} bits. Combien de mots binaires distincts existe-t-il ?','codes',lambda a,b,c:2**b),
    'electronics:5':('Un signal idéal parcourt {a} m avec un retard linéique constant de {b} ns/m. Quel est son retard ?','ns',lambda a,b,c:a*b),
    'electronics:6':('On additionne deux mesures dont les erreurs absolues sont majorées par {a} mV et {b} mV. Quelle borne prudente en résulte ?','mV',lambda a,b,c:a+b),
    'telecommunications:1':('Un canal idéal transfère {a} bits utiles par seconde pendant {b} secondes. Quel volume utile transfère-t-il ?','bits',lambda a,b,c:a*b),
    'telecommunications:2':('Dans un milieu uniforme non dispersif, une onde se déplace à {a} m/s et oscille à {b} Hz. Donne sa longueur d’onde.','m',lambda a,b,c:F(a,b)),
    'telecommunications:3':('Un signal de bande de base idéal est limité à {a} Hz. Indique la borne stricte que sa fréquence d’échantillonnage doit dépasser.','Hz',lambda a,b,c:2*a),
    'telecommunications:4':('Une trame abstraite contient {a} octets utiles et {b} octets supplémentaires. Quelle fraction de la trame est utile ?','',lambda a,b,c:F(a,a+b)),
    'telecommunications:5':('Dans le modèle de champ lointain libre à gains constants et fréquence fixe, la distance est multipliée par {b}. Donne le rapport final/initial de puissance reçue.','',lambda a,b,c:F(1,b*b)),
    'cybersecurity:4':('Un audit fictif a examiné {a} contrôles et doit encore en examiner {b}. Quelle fraction des contrôles prévus est examinée ?','',lambda a,b,c:F(a,a+b)),
}

# Five distinct situations per qualitative target. Each entry has one correct
# choice followed by distractors. No system operations or external data.
CONCEPTS={
 'computing:4':(
  ('Une suite passe mais ne couvre pas les entrées vides. Que reste-t-il à faire ?','Tester les entrées vides','Déclarer tout prouvé','Supprimer les cas limites'),
  ('Un test révèle une erreur sur une entrée. Que doit-on conserver après correction ?','Un test de non-régression','Seulement une capture de succès','Aucun cas de test'),
  ('Deux suites de tests passent, mais couvrent des comportements différents. Quel renseignement est utile ?','Les comportements effectivement couverts','Uniquement le nom des suites','La couleur du rapport'),
  ('Un résultat numérique est validé par un seul exemple. Quelle limite subsiste ?','Les autres entrées restent non vérifiées','Toutes les entrées sont prouvées','La précision est nécessairement parfaite'),
  ('Une nouvelle branche conditionnelle vient d’être ajoutée. Quel contrôle apporter ?','Tester les deux issues pertinentes','Ignorer la branche','Supprimer les tests précédents')),
 'computing:6':(
  ('Un algorithme est exécuté une fois et l’autre dix fois. Quelle correction rend la comparaison plus solide ?','Répéter les mesures pour les deux','Garder uniquement le minimum','Changer aussi le matériel'),
  ('Un benchmark change à la fois le processeur et le programme. Comment isoler l’effet du programme ?','Garder le matériel constant','Modifier encore le réseau','Ne pas documenter les machines'),
  ('Les temps de deux méthodes varient fortement. Que faut-il publier ?','Plusieurs mesures et leur variabilité','Seulement le meilleur temps','Un résultat inventé'),
  ('Deux méthodes traitent des tailles différentes. Quel protocole facilite une comparaison équitable ?','Comparer sur les mêmes tailles','Choisir des tailles au hasard sans les noter','Écarter les mesures défavorables'),
  ('Un résultat rapide ne se reproduit pas. Quelle décision est raisonnable ?','Documenter l’échec et répéter','Déclarer le record universel','Masquer les répétitions')),
 'ai:1':(
  ('Un programme choisit entre les étiquettes chat et chien. Quelle tâche effectue-t-il ?','Classification','Tri alphabétique de fichiers','Chiffrement'),
  ('Un système répartit des messages entre deux catégories prédéfinies. Quelle tâche est décrite ?','Classification binaire','Régression de température','Compression audio'),
  ('Un programme prédit une catégorie de document. Que produit-il ?','Une étiquette prédite','Une preuve mathématique','Un mot de passe'),
  ('Un capteur fictif classe un signal comme calme ou agité. Quel type de sortie ?','Une catégorie','Une longueur d’onde exacte','Une clé privée'),
  ('Une nouvelle image est mal étiquetée par le classifieur. Quelle conclusion est justifiée ?','La classification peut se tromper','Toutes les prédictions sont fausses','Le modèle ne peut jamais évoluer')),
 'ai:6':(
  ('Un test final est consulté à chaque réglage. Que devient son indépendance ?','Elle est compromise','Elle augmente','Elle est garantie'),
  ('Deux modèles sont sélectionnés selon un lot de validation. Quel lot utiliser ensuite pour le bilan final ?','Un test distinct réservé','Le même lot de sélection','Les exemples appris'),
  ('Un artefact de test figure dans les données d’entraînement. Quel risque apparaît ?','Fuite de données','Indépendance parfaite','Absence de tout biais'),
  ('Une équipe ajuste les hyperparamètres après chaque score du test final. Quelle correction appliquer ?','Employer un lot de validation séparé','Mémoriser les réponses du test','Multiplier les consultations du test'),
  ('Une évaluation indépendante doit mesurer des données non consultées. Quel contrôle convient ?','Vérifier la séparation des lots','Réutiliser des doublons du test','Choisir les exemples déjà réussis')),
 'robotics:5':(
  ('Un robot virtuel reçoit une donnée de distance périmée. Quelle réaction convient à ce modèle ?','Suspendre et réévaluer la perception','Accélérer','Ignorer la donnée'),
  ('Un capteur indispensable devient indisponible dans une simulation. Quelle stratégie est raisonnable ?','Activer le repli prévu','Supposer le trajet libre','Forcer le déplacement'),
  ('Deux mesures de position simulées se contredisent. Que faire avant de poursuivre ?','Vérifier la cohérence des mesures','Choisir arbitrairement la plus favorable','Supprimer les deux mesures'),
  ('Une trajectoire virtuelle ne peut plus être validée dans le périmètre sûr. Que privilégier ?','Un état sûr défini et une réévaluation','La vitesse maximale','La poursuite sans contrôle'),
  ('La confiance d’une perception simulée chute soudainement. Quelle décision dépend du modèle ?','Évaluer les limites et appliquer le repli','Ignorer toute incertitude','Considérer la confiance comme une certitude')),
 'robotics:6':(
  ('Deux commandes sont évaluées sur des parcours distincts. Que changer ?','Utiliser des parcours comparables','Garder les meilleurs essais seuls','Supprimer les échecs'),
  ('Les essais de deux contrôleurs n’utilisent pas les mêmes perturbations. Quel contrôle ajouter ?','Appliquer des perturbations identiques','Modifier plusieurs paramètres sans trace','Masquer les perturbations'),
  ('Un contrôleur échoue une fois sur un terrain virtuel. Comment traiter cet essai ?','Conserver et documenter l’échec','Le supprimer du bilan','Présumer une réussite'),
  ('Une seule trajectoire favorise un contrôleur. Quelle preuve supplémentaire chercher ?','Répéter sur plusieurs scénarios communs','Conclure immédiatement','Comparer des unités incompatibles'),
  ('Un changement de capteur intervient entre deux tests. Que documenter ?','Les conditions et leurs différences','Seulement le meilleur résultat','Aucune modification')),
 'electronics:1':(
  ('Dans un circuit série idéal, la liaison est interrompue. Quel courant permanent subsiste ?','Aucun courant','Le courant double','Un courant infini'),
  ('Une lampe idéale est alimentée par une seule boucle rompue. Quel courant la traverse durablement ?','Zéro','Un courant accru','Un courant alternatif imposé'),
  ('Un interrupteur ouvert sépare les deux extrémités d’une branche idéale. Quel chemin fermé reste-t-il dans cette branche ?','Aucun chemin','Deux chemins','Un court-circuit'),
  ('Dans un modèle résistif à une seule boucle, le fil de retour est coupé. Quel est le courant stationnaire ?','Nul','Infini','Indépendant de la coupure'),
  ('Une branche résistive abstraite est isolée par un interrupteur ouvert, sans fuite. Quelle observation idéale ?','Pas de courant permanent','Un courant constant non nul','Un courant dix fois plus grand')),
 'telecommunications:6':(
  ('Deux débits sont mesurés sous des charges différentes. Comment limiter ce biais ?','Égaliser la charge','Changer aussi la distance','Garder le plus grand résultat'),
  ('Un canal est mesuré une fois par configuration. Quelle amélioration est pertinente ?','Répéter les mesures','Écarter toutes les mesures lentes','Inventer une moyenne'),
  ('La distance varie entre deux essais. Que documenter ?','La distance et les conditions radio','Seulement le nom du canal','Uniquement le maximum'),
  ('Deux séries de mesures ont des variabilités différentes. Quel résultat supplémentaire présenter ?','La dispersion des mesures','Une valeur favorable unique','Une affirmation sans données'),
  ('On change simultanément plusieurs réglages de communication. Comment isoler un effet ?','Contrôler les autres conditions','Changer encore toutes les variables','Masquer les réglages')),
 'cybersecurity:1':(
  ('Deux comptes fictifs partagent un même secret. Quelle pratique limite la propagation d’un incident ?','Utiliser des secrets distincts','Partager le secret davantage','Supprimer la protection'),
  ('Un gestionnaire de secrets facilite quelle pratique ?','Créer des secrets distincts','Rendre les secrets publics','Éviter toute mise à jour'),
  ('Un facteur d’authentification supplémentaire est activé. Quelle conclusion est raisonnable ?','Certains risques diminuent','Tous les risques disparaissent','Les sauvegardes sont inutiles'),
  ('Un secret d’un compte fictif est compromis. Pourquoi éviter sa réutilisation ?','Limiter les autres comptes concernés','Assurer une récupération automatique','Éliminer tous les risques'),
  ('Une équipe propose un secret commun à tous les services fictifs. Quel principe privilégier ?','Des secrets séparés et protégés','Un secret public','Le partage sans contrôle')),
 'cybersecurity:2':(
  ('Un rôle fictif doit lire un fichier sans le modifier. Quel droit suffit ?','Lecture','Administration','Suppression'),
  ('Un service abstrait ne doit que consulter une liste. Quel droit est superflu ?','Modification','Consultation','Lecture'),
  ('Une autorisation temporaire n’est plus nécessaire. Quel principe s’applique ?','Retirer le droit devenu inutile','Étendre tous les droits','Accorder administration'),
  ('Un rôle fictif est créé pour une tâche précise. Comment choisir ses droits ?','Limiter au besoin réel','Autoriser toutes les actions','Copier le rôle le plus puissant'),
  ('Un utilisateur fictif demande un droit sans besoin identifié. Quelle décision respecte le moindre privilège ?','Ne pas l’accorder sans justification','Tout accorder','Supprimer le contrôle')),
 'cybersecurity:3':(
  ('Une action abstraite n’a pas de permission explicite. Que fait le refus par défaut ?','La refuse','L’autorise','Accorde administration'),
  ('Une permission de modification est absente dans une politique fictive. Quel droit en résulte ?','Aucune modification autorisée','Modification libre','Tous les droits'),
  ('Un nouveau type d’action n’est pas décrit par la politique. Quelle décision est cohérente ?','Refus jusqu’à autorisation','Autorisation implicite','Suppression de la politique'),
  ('Une règle fictive ne permet que la lecture. Une écriture non décrite doit être…','Refusée','Autorisée','Transformée en administration'),
  ('Dans un système abstrait, aucune règle ne correspond à une requête. Quelle réponse appliquer ?','Refus par défaut','Acceptation par défaut','Élévation automatique')),
 'cybersecurity:5':(
  ('Deux politiques obligatoires permettent respectivement lecture et écriture, puis lecture seule. Quel droit commun ?','Lecture','Écriture','Tous les droits'),
  ('A et B doivent autoriser; A permet écriture, B permet écriture et lecture. Quel droit effectif ?','Écriture','Lecture','Administration'),
  ('A permet seulement lecture, B seulement suppression; les deux sont requises. Quel droit effectif ?','Aucun','Lecture','Suppression'),
  ('A permet lecture et suppression; B permet lecture et écriture. Quel droit est commun ?','Lecture','Suppression','Écriture'),
  ('Les deux politiques exigées sont vides. Quelles permissions sont communes ?','Aucune','Toutes','Administration')),
 'cybersecurity:6':(
  ('Une évaluation défensive fictive atteint une zone non autorisée. Quelle décision ?','S’arrêter et demander un accord explicite','Continuer sans accord','Cacher le changement'),
  ('Le périmètre d’une étude défensive doit changer. Que faut-il avant de l’étendre ?','Une autorisation explicite mise à jour','Une présomption d’accord','Aucun contrôle'),
  ('Une organisation fictive autorise uniquement un environnement de test. Où rester ?','Dans le périmètre autorisé','Sur tous les systèmes','Hors du périmètre sans accord'),
  ('Une évaluation défensive rencontre des données sensibles inattendues. Quel principe appliquer ?','Respecter le périmètre et protéger les données','Publier les données','Les ignorer et tout poursuivre'),
  ('Le responsable d’un audit fictif demande un rapport. Que documenter ?','Méthode, périmètre et limites','Uniquement les réussites','Des résultats non mesurés')),
}


def _item(target,index,scope):
    if not isinstance(target,str) or target not in TRANSFER or type(index) is not int or not 0<=index<COUNT:
        raise ValueError('unknown review target or variant')
    if not isinstance(scope,str) or not re.fullmatch(r'[0-9a-f]{32}',scope):
        raise ValueError('invalid review scope')
    if target in CALCULATIONS:
        template,unit,reference=CALCULATIONS[target]
        a,b,c=23+3*index,3+index,2+index
        question=template.format(a=a,b=b,c=c,total=a+b)
        answer,options=str(reference(a,b,c)),[]
    else:
        question,answer,*distractors=CONCEPTS[target][index]
        options=[answer,*distractors]
        random.Random(sha([scope,target,index])).shuffle(options)
        unit=''
    public={'target':target,'variant':index,'question':question,'unit':unit,'options':options,
            'answer_format':'option_exacte' if options else 'nombre_ou_fraction'}
    return {**public,'id':sha([scope,public])},answer


def exercise(target,index,scope):
    return _item(target,index,scope)[0]


def grade(target,index,scope,question_id,response,unit):
    q,answer=_item(target,index,scope)
    if (question_id!=q['id'] or not isinstance(response,str) or len(response)>128
            or not 1<=len(response.strip())<=64 or not isinstance(unit,str) or len(unit)>32):
        raise ValueError('invalid review answer or scope')
    value=response.strip()
    if q['options']:
        if value not in q['options']:
            raise ValueError('unknown review option')
        correct=value==answer
    else:
        if not NUMERIC.fullmatch(value):
            raise ValueError('bounded numeric answer required')
        correct=F(value.replace(',','.'))==F(answer)
    return correct and unit==q['unit']


def coverage():
    if set(CALCULATIONS)&set(CONCEPTS) or set(CALCULATIONS)|set(CONCEPTS)!=set(TRANSFER):
        raise ValueError('review curriculum mismatch')
    for target in TRANSFER:
        prompts=[exercise(target,i,'0'*32)['question'] for i in range(COUNT)]
        if len(set(prompts))!=COUNT or TRANSFER[target][0] in prompts:
            raise ValueError('review prompt repetition')
    return {'targets':sorted(TRANSFER),'prompts_per_target':COUNT,
            'total_templates':len(TRANSFER)*COUNT,'independent_assessment':False}
