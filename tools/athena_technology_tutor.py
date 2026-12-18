"""Bounded guided practice for the 36 technology targets; not an independent exam."""
from copy import deepcopy
from fractions import Fraction as F
import random
import re

if __package__:
    from . import athena_technology_teaching as teaching
    from .logos_code_execution_policy import sha
else:
    import athena_technology_teaching as teaching
    from logos_code_execution_policy import sha

# Distinct near-transfer prompts: question, unit, reference, choices.
TRANSFER = {
    'computing:1': ('Une mémoire fictive stocke 20 octets utiles. Combien de bits utiles ?', 'bits', '160', ()),
    'computing:2': ('Une recherche linéaire trouve la cible au dernier rang d’une liste de 17 éléments. Combien de comparaisons de clés ?', 'comparaisons','17',()),
    'computing:3': ('Un arbre binaire parfait a une racine et exactement quatre niveaux (racine incluse). Combien de nœuds ?', 'nœuds','15',()),
    'computing:4': ('Un nouveau cas limite n’a jamais été testé. Que faire pour augmenter la preuve disponible ?', '', 'Ajouter un test ciblé', ('Ajouter un test ciblé','Déclarer le logiciel sans défaut','Ignorer le cas limite')),
    'computing:5': ('Un groupe de 20 répliques exige une majorité strictement supérieure à la moitié. Combien de membres au minimum ?', 'répliques','11',()),
    'computing:6': ('Deux algorithmes sont mesurés chacun sur une entrée différente. Quelle amélioration réduit ce biais ?', '', 'Utiliser les mêmes entrées', ('Utiliser les mêmes entrées','Garder seulement le meilleur résultat','Écarter les résultats lents')),
    'ai:1': ('Un programme attribue à un texte la catégorie « sport » ou « science ». Quel type de tâche réalise-t-il ?', '', 'Classification de textes', ('Classification de textes','Addition numérique','Compression sans perte')),
    'ai:2': ('Sur 25 images étiquetées, 20 prédictions correspondent aux étiquettes. Quelle est la fraction exacte de prédictions correctes ?', '', '4/5',()),
    'ai:3': ('Un système classe 25 observations comme positives; 20 le sont effectivement. Quelle est sa précision positive ?', '', '4/5',()),
    'ai:4': ('Un classifieur a 15 vrais positifs, 5 faux positifs et 5 faux négatifs. Quel est son F1 ?', '', '3/4',()),
    'ai:5': ('Pour une matrice de scores dense complète de 16 positions et 4 têtes, combien de scores sont calculés ?', 'scores','1024',()),
    'ai:6': ('Un modèle est choisi après comparaison sur plusieurs lots. Quel lot doit rester inutilisé jusqu’à l’évaluation finale ?', '', 'Un lot final distinct', ('Un lot final distinct','Le lot d’entraînement recopié','Le lot utilisé pour choisir le modèle')),
    'robotics:1': ('Une roue de 20 dents tourne à 90 tr/min et entraîne une roue idéale de 30 dents. Quel est le module de la vitesse de sortie ?', 'tr/min','60',()),
    'robotics:2': ('Dans un modèle d’écho, une onde avance à 20 m/s et revient après 3 s. À quelle distance se trouve l’obstacle immobile ?', 'm','30',()),
    'robotics:3': ('Dans le modèle différentiel idéal sans glissement, une roue parcourt 12 m et l’autre 8 m vers l’avant. Quelle est la distance curviligne du milieu de l’essieu ?', 'm','10',()),
    'robotics:4': ('Un contrôleur proportionnel normalisé reçoit une erreur de -3 et utilise un gain 5. Quelle est la commande avant saturation ?', '', '-15',()),
    'robotics:5': ('Un robot simulé perd une mesure indispensable à la vérification du trajet. Quelle réaction est appropriée dans ce scénario ?', '', 'Passer à un état de repli et réévaluer', ('Passer à un état de repli et réévaluer','Poursuivre à vitesse maximale','Supposer que tout est libre')),
    'robotics:6': ('Deux contrôleurs ont des résultats différents après une perturbation. Comment comparer les résultats équitablement ?', '', 'Répéter les mêmes perturbations et conserver les échecs', ('Répéter les mêmes perturbations et conserver les échecs','Supprimer les résultats défavorables','Changer le robot pour chaque essai')),
    'electronics:1': ('Un interrupteur idéal coupe la seule branche d’un circuit résistif série alimenté. Que devient le courant permanent ?', '', 'Il est nul', ('Il est nul','Il devient infini','Il double')),
    'electronics:2': ('Dans le modèle résistif idéal, une tension de 24 V est appliquée à une résistance de 6 Ω. Quel est le courant ?', 'A','4',()),
    'electronics:3': ('Un diviseur idéal non chargé comporte 2 Ω puis 6 Ω, avec une tension totale de 12 V. Quelle est la tension sur 6 Ω ?', 'V','9',()),
    'electronics:4': ('Un convertisseur idéal possède 8 bits. Combien de codes numériques sont possibles ?', 'codes','256',()),
    'electronics:5': ('Une ligne uniforme fictive de 15 m possède un retard de 4 ns/m. Quel retard total ?', 'ns','60',()),
    'electronics:6': ('Deux erreurs de mesures additionnées ont des bornes absolues de 13 mV et 7 mV. Quelle borne prudente pour leur somme ?', 'mV','20',()),
    'telecommunications:1': ('Un canal idéal transmet 240 bits utiles en 4 s à débit constant. Quel est son débit utile ?', 'bits/s','60',()),
    'telecommunications:2': ('Dans un milieu non dispersif, la vitesse est 30 m/s et la fréquence 5 Hz. Quelle est la longueur d’onde ?', 'm','6',()),
    'telecommunications:3': ('Pour un signal idéal de bande de base limité à 25 Hz, quelle borne stricte faut-il dépasser pour la fréquence d’échantillonnage ?', 'Hz','50',()),
    'telecommunications:4': ('Une trame de 100 octets contient 80 octets de charge utile. Quelle est sa fraction utile ?', '', '4/5',()),
    'telecommunications:5': ('En espace libre idéal et champ lointain, une distance est divisée par deux à gains et fréquence constants. Quel est le rapport de puissance reçue finale/initiale ?', '', '4',()),
    'telecommunications:6': ('Deux essais de débit ont des charges différentes. Quel protocole rend leur comparaison plus interprétable ?', '', 'Contrôler la charge et répéter les mesures', ('Contrôler la charge et répéter les mesures','Comparer uniquement les maxima','Ignorer les conditions')),
    'cybersecurity:1': ('Deux services fictifs utilisent chacun un secret différent. Que limite cette pratique ?', '', 'La propagation liée à la réutilisation du secret', ('La propagation liée à la réutilisation du secret','Toute forme de risque','La nécessité de mises à jour')),
    'cybersecurity:2': ('Un rôle fictif doit consulter un rapport sans le modifier. Quel droit supplémentaire est inutile ?', '', 'Écriture', ('Écriture','Lecture','Consultation du rapport')),
    'cybersecurity:3': ('Dans une politique abstraite de refus par défaut, une permission de lecture est absente. Quelle décision appliquer ?', '', 'Refus de lecture', ('Refus de lecture','Lecture autorisée implicitement','Accès administrateur')),
    'cybersecurity:4': ('Un audit fictif prévoit 50 contrôles; 35 sont vérifiés. Quelle est sa couverture ?', '', '7/10',()),
    'cybersecurity:5': ('Les politiques fictives A et B doivent toutes deux autoriser une opération. A autorise seulement lecture, B seulement écriture. Quel droit commun subsiste ?', '', 'Aucun droit', ('Aucun droit','Lecture et écriture','Écriture seule')),
    'cybersecurity:6': ('Une évaluation défensive fictive atteint la limite du périmètre autorisé. Quelle conduite adopter ?', '', 'S’arrêter et obtenir une autorisation explicite avant extension', ('S’arrêter et obtenir une autorisation explicite avant extension','Continuer sans accord','Masquer le changement de périmètre')),
}

PASS = ('unassisted_first_attempt','correct_after_support_or_retry')
NUMERIC = re.compile(r'[+-]?[0-9]{1,18}(?:[.,][0-9]{1,18}|/[1-9][0-9]{0,17})?')


def coverage():
    expected = set(teaching.coverage()['targets_with_example'])
    if set(TRANSFER) != expected:
        raise ValueError('technology transfer curriculum mismatch')
    return {'practice_targets':sorted(expected),'transfer_targets':sorted(TRANSFER),
            'scope':'illustrative_near_transfer','mastery_certified':False}


class TechnologyTutor:
    """Single-discipline in-memory progression. Advancement is a local teaching rule."""
    def __init__(self, discipline, start_level=1, seed=0):
        if not isinstance(discipline,str) or type(start_level) is not int or not 1 <= start_level <= 6:
            raise ValueError('invalid discipline or level')
        if f'{discipline}:{start_level}' not in TRANSFER or type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError('unknown discipline or invalid seed')
        self._discipline, self._level, self._seed = discipline,start_level,seed
        self._history = {}
        self._recommended = None
        self._enter('practice')

    @property
    def _target(self):
        return f'{self._discipline}:{self._level}'

    def _enter(self, phase):
        self._phase = phase
        self._attempts = self._hints = 0
        self._practice_seed = (self._seed+self._level-1) % 2**32
        if phase == 'practice':
            public = teaching.exercise(self._target,self._practice_seed)
            self._legacy_id = public.pop('id')
        else:
            question,unit,_,choices = TRANSFER[self._target]
            options = list(choices)
            random.Random(self._practice_seed).shuffle(options)
            public = {'target':self._target,'question':question,'unit':unit,'options':options,
                      'answer_format':'option_exacte' if options else 'nombre_ou_fraction'}
        self._question = {**public,'id':sha({'question':public,'phase':phase,'seed':self._seed})}

    def status(self):
        return {'discipline':self._discipline,'target':self._target,'level':self._level,'phase':self._phase,
                'question':deepcopy(self._question) if self._phase != 'complete' else None,
                'attempts':self._attempts,'hints':self._hints,'history':deepcopy(self._history),
                'recommended_target':self._recommended,
                'levels_with_progression_evidence':sum(p.get('advance_allowed',False) for p in self._history.values()),
                'mastery_certified':False,'reasoning_verified':False,'retention_verified':False,
                'independent_assessment':False}

    def _finish(self, outcome):
        current = self._history.setdefault(self._target,{})
        current[self._phase] = {'outcome':outcome,'attempts':self._attempts,'hints':self._hints}
        if self._phase == 'practice':
            self._enter('transfer')
            return
        # Hints/retries on practice are allowed; transfer must be correct first and unassisted.
        advance = current['practice']['outcome'] in PASS and outcome == 'unassisted_first_attempt'
        current['advance_allowed'] = advance
        if advance and self._level < 6:
            self._level += 1
            self._enter('practice')
        else:
            self._recommended = None if advance else self._target
            self._phase = 'complete'
            self._attempts = self._hints = 0

    def _check(self, response, unit):
        if not isinstance(response,str) or len(response)>128 or not 1 <= len(response.strip()) <= 64 or not isinstance(unit,str) or len(unit)>32:
            raise ValueError('invalid response or unit')
        if self._phase == 'practice':
            result = teaching.grade(self._target,self._practice_seed,self._legacy_id,response,unit)
            return result['passed'],result['unit_correct'],result['answer']
        _,expected_unit,answer,choices = TRANSFER[self._target]
        value=response.strip()
        if choices:
            if value not in choices:
                raise ValueError('unknown option')
            correct = value==answer
        else:
            if not NUMERIC.fullmatch(value):
                raise ValueError('bounded numeric answer required')
            correct = F(value.replace(',','.'))==F(answer)
        return correct and unit==expected_unit,unit==expected_unit,answer

    def act(self, action, question_id, response=None, unit=None):
        if self._phase == 'complete' or question_id != self._question['id']:
            raise ValueError('stale or completed question')
        if action not in ('hint','attempt','skip') or (action != 'attempt' and (response is not None or unit is not None)):
            raise ValueError('invalid action')
        if action == 'hint':
            if self._hints:
                raise ValueError('hint already provided')
            self._hints = 1
            item = teaching.lesson(self._target)
            return {**self.status(),'feedback':item['explanation']+' Méthode : '+item['formula']}
        if action == 'skip':
            self._finish('skipped')
            return {**self.status(),'feedback':'Exercice passé, aucune réussite enregistrée.'}
        passed,unit_correct,reference=self._check(response,unit)
        self._attempts+=1
        if passed:
            outcome='unassisted_first_attempt' if self._attempts==1 and not self._hints else 'correct_after_support_or_retry'
            self._finish(outcome)
            feedback='Correct. Explique la démarche avec tes propres mots.'
        elif self._attempts>=3:
            expected_unit=self._question['unit']
            self._finish('not_demonstrated')
            feedback='Trois essais incorrects. Référence de cet exercice : '+reference+(' '+expected_unit if expected_unit else '')+'. Revoir la méthode.'
        elif not unit_correct:
            feedback='L’unité ne correspond pas à celle demandée. Vérifie aussi le résultat.'
        else:
            feedback='Réponse incorrecte. Vérifie le raisonnement et les données; demande un indice si nécessaire.'
        return {**self.status(),'feedback':feedback}
