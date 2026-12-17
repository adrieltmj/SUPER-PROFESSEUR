"""Offline extension of the 246-record ADRIEL candidate. No model updates."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import tempfile
from .adriel_v3 import BASE, build, digest, fingerprint
from .athena_adriel import TARGETS, generate

# Each case is constructed backwards from an integer solution c.
# Fields: objective, problem, worked expression, unit, explanatory feedback.
CASES = """mathematics:2|Un rectangle a une aire de {ac} cm² et un côté de {a} cm. Quelle est la longueur de l’autre côté ?|{ac} / {a}|cm|Le produit des deux côtés doit redonner l’aire.
physics:2|Une masse de {a} kg subit une force résultante constante de {ac} N. Retrouve l’accélération à partir de la force et de la masse.|{ac} / {a}|m/s²|Divise la force résultante par la masse.
chemistry:2|On répartit {triple} atomes en groupes de trois. Combien de groupes cela représente-t-il ?|{triple} / 3|groupes|Un groupe entier contient trois atomes.
biology:4|Une série de comptages d’oiseaux contient {high}, {low}, {c}, {high2} et {low2}. Quelle est la médiane ?|({low} + {high}) / 2|oiseaux|Trie les cinq valeurs. La troisième est {c}. Ici les deux voisines sont symétriques, ce qui permet une vérification particulière.
astronomy:4|Sur une image astronomique, une étoile et le fond donnent {sum} comptes. Un fond uniforme apporte {a} comptes dans la même ouverture. Quel est le signal net ?|{sum} - {a}|comptes|Soustrais le fond estimé dans une ouverture de même taille.
statistics:2|Une urne contient uniquement des billes bleues et {rest} billes rouges. Sur {total} billes équiprobables, combien de chances sur {total} a-t-on de tirer une bleue ?|{total} - {rest}|cas favorables|Retire les billes rouges du total pour compter les issues favorables.
computing:3|Une file vide reçoit {sum} tâches puis en traite {a}, sans autre arrivée. Combien restent en attente ?|{sum} - {a}|tâches|Le bilan de file est le nombre d’entrées moins les sorties.
ai:4|Sur {total} exemples, un modèle classe correctement {rest} cas. Combien d’erreurs a-t-il faites ?|{total} - {rest}|erreurs|Chaque exemple reçoit exactement une prédiction.
robotics:4|Une commande proportionnelle non saturée vaut {ac} avec un gain de {a}. Quelle erreur positive a produit cette commande ?|{ac} / {a}|unités|La commande est le produit du gain par l’erreur.
electronics:4|Un capteur affiche {sum} mV et présente un décalage positif de {a} mV avec un gain unitaire. Quelle est la mesure corrigée ?|{sum} - {a}|mV|Retire le décalage avant d’interpréter la mesure.
telecommunications:4|Un canal idéal transmet {ac} Mbit en {a} secondes à débit constant. Quel est le débit utile ?|{ac} / {a}|Mbit/s|Divise le volume utile par la durée en secondes.
cybersecurity:4|Un audit fictif examine {total} comptes. Pour {rest} comptes, la revue est documentée. Combien restent à vérifier ?|{total} - {rest}|comptes|Le complément de la liste documentée donne le travail restant.
civil:2|Dans une maquette idéale, {a} appuis identiques se partagent également une charge de {ac} N. Quelle charge reçoit chaque appui ?|{ac} / {a}|N|Divise la charge totale par le nombre d’appuis sous l’hypothèse de répartition égale.
mechanical:2|Un travail de {ac} J accompagne un déplacement de {a} m. Quelle force constante parallèle au déplacement et de même sens le produit ?|{ac} / {a}|N|Dans ce cas, le travail est le produit de la force par la distance.
electrical:2|Dans un circuit idéal en régime continu, un récepteur absorbe {ac} W sous {a} V. Quelle est l’intensité ?|{ac} / {a}|A|La puissance absorbée vaut tension multipliée par intensité.
industrial:2|Un atelier produit {ac} pièces en {a} heures. Quel est le débit moyen ?|{ac} / {a}|pièces/h|Rapporte la quantité terminée au temps total.
architecture:2|À l’échelle 1/100, une longueur réelle de {hundred} cm mesure combien de centimètres sur le dessin ?|{hundred} / 100|cm|Les deux longueurs doivent être exprimées dans la même unité.
energy:2|Une machine reçoit {sum} J et en dissipe {a} J sans stockage. Quelle énergie utile reste disponible ?|{sum} - {a}|J|Le bilan répartit l’énergie reçue entre énergie utile et pertes.
medicine:6|Dans une étude fictive, {total} dossiers sont attendus et {rest} sont complets. Combien sont incomplets ?|{total} - {rest}|dossiers|Soustrais le nombre de dossiers complets au nombre attendu, sans tirer de conclusion clinique.
pharmacy:6|Une étude de répétabilité contient {ac} lectures, avec exactement {a} lectures par lot. Combien de lots distincts ont été examinés ?|{ac} / {a}|lots|Les répétitions techniques d’un même lot ne créent pas de lots supplémentaires.
agronomy:4|Une ferme fictive récolte {ac} tonnes sur {a} hectares. Quel est le rendement moyen ?|{ac} / {a}|t/ha|Le rendement surfacique rapporte la récolte à la surface cultivée.
geology:3|Sur une carte au 1/1 000, deux points ont une distance réelle de {ten} m. Retrouve la longueur sur la carte à partir de la distance réelle.|{ten} / 10|cm|Un centimètre sur cette carte correspond à dix mètres sur le terrain.
ecology:4|Au cours de {a} heures, une équipe note {ac} observations. Quel est le taux moyen horaire ?|{ac} / {a}|observations/h|Divise par la durée totale. Un même individu peut être observé plusieurs fois.
anatomy:6|Une étude anatomique compte {ac} annotations. Chacune des images a été annotée exactement une fois par chacun des {a} lecteurs. Combien d’images distinctes ont été étudiées ?|{ac} / {a}|images|Distingue le nombre d’images et le nombre de lectures.
philosophy:5|Sur {sum} cas où la prémisse P est vraie, la conclusion Q est vraie dans {a} cas. Combien de cas réfutent la proposition universelle « si P alors Q » ?|{sum} - {a}|contre-exemples|Une implication est fausse quand la prémisse est vraie et la conclusion fausse.
psychology:4|Une enquête longitudinale fictive commence avec {total} participants. Ils sont {rest} à la seconde mesure, sans nouvel inscrit. Combien manquent à cette mesure ?|{total} - {rest}|participants|Calcule la différence des effectifs. Elle ne suffit pas à expliquer les absences.
history:1|Entre le 1er janvier {year} et le 1er janvier {end}, combien d’années entières se sont écoulées ?|{end} - {year}|ans|Les deux dates ont le même jour et le même mois. Ne compte pas deux fois les bornes.
geography:2|Une région fictive de {a} km² compte {ac} habitants. Quelle est sa densité moyenne ?|{ac} / {a}|habitants/km²|Divise le nombre d’habitants par la superficie. Une moyenne peut masquer des concentrations locales.
sociology:4|Une enquête reçoit {sum} réponses dont {a} doublons à retirer. Combien de réponses distinctes reste-t-il ?|{sum} - {a}|réponses|Retire seulement les copies excédentaires.
linguistics:5|Un mot apparaît {ac} fois dans un corpus de {thousand} mots. Quelle est sa fréquence pour mille mots ?|{ac} * 1000 / {thousand}|occurrences pour mille|La normalisation permet de comparer des corpus de tailles différentes.
economics:2|Au même prix, la demande est de {sum} unités et l’offre de {a}. Combien d’unités demandées restent sans offre ?|{sum} - {a}|unités|La demande excédentaire est la différence positive entre demande et offre.
finance:1|Un budget fictif prévoit {sum} jetons de recettes et {a} jetons de dépenses. Quel solde reste-t-il ?|{sum} - {a}|jetons|Soustrais les sorties des entrées de la même période.
law:5|Deux chartes imaginaires donnent {sum} et {a} jours de réponse selon des règles de décompte identiques. Quel est l’écart entre les délais ?|{sum} - {a}|jours|Soustrais le délai le plus court du plus long en conservant la même unité.
management:4|Deux tâches successives durent ensemble {sum} heures sans interruption. La première dure {a} heures. Combien dure la seconde ?|{sum} - {a}|heures|Sans chevauchement ni attente, la durée totale est la somme des durées.
accounting:3|Un bilan fictif comprend {sum} points d’actifs et {a} de dettes. Quel montant de capitaux propres équilibre ce bilan simplifié ?|{sum} - {a}|points|Les actifs sont égaux à la somme des dettes et des capitaux propres.
entrepreneurship:4|Dans un jeu, les coûts fixes sont de {ac} points. Chaque vente apporte {a} points après coûts variables. Combien de ventes couvrent exactement les coûts fixes ?|{ac} / {a}|ventes|Multiplie le nombre de ventes par la contribution unitaire pour vérifier le seuil."""


def variants():
    rng = random.Random(31415)
    for line in CASES.splitlines():
        target, problem, expression, unit, note = line.split('|')
        for i,c in enumerate(rng.sample(range(5,46),12)):
            a = rng.randrange(2,16)
            data = dict(a=a,c=c,ac=a*c,triple=3*c,high=c+2,low=c-2,high2=c+4,
                        low2=c-4,sum=a+c,rest=60-c,total=60,hundred=c*100,ten=c*10,
                        year=1870+a,end=1870+a+c,thousand=a*1000)
            text = problem.format(**data)
            operation = expression.format(**data)
            method = note.format(**data)
            mode = ('solve','audit','audit','hint')[i%4]
            response = f'{method} {operation} = {c} {unit}.'
            if mode=='audit':
                valid = i%4==1
                proposed = c if valid else c+rng.choice([-3,-2,1,2,3])
                text += f'\nUn élève propose {proposed} {unit}. Vérifie son résultat et justifie ton verdict.'
                response = ('Le résultat est correct. ' if valid else 'Le résultat est incorrect. ')+response
            if mode=='hint':
                text += '\nDonne uniquement un indice, sans livrer le résultat.'
                response = method if target!='biology:4' else 'Classe les cinq valeurs par ordre croissant et repère celle du milieu.'
            row = dict(id=sha256(text.encode()).hexdigest(),target=target,kind=mode,
                       family='case-'+target,messages=[
                           dict(role='system',content='Tu es ADRIEL, professeur IA. Adapte ton explication à la demande.'),
                           dict(role='user',content=text),dict(role='assistant',content=response)])
            yield row, operation, c


def assemble(out):
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)/'base'
        original = build(base)
        rows = [json.loads(s) for s in (base/'candidate.jsonl').read_text(encoding='utf8').splitlines()]
    for row in rows:
        row.update(kind='original',family='original-'+row['target'])
    rows.extend(r for r,_,_ in variants())
    corpus = generate()
    excluded = {fingerprint(x['prompt']) for s in ('validation','holdout') for x in corpus[s]}
    prompts,ids = set(),set()
    for row in rows:
        prompt = row['messages'][1]['content']
        key = ' '.join(prompt.casefold().split())
        if (key in prompts or row['id'] in ids or row['target'] not in TARGETS
                or fingerprint(prompt.splitlines()[0]) in excluded):
            raise ValueError('Collision or unknown target: '+prompt)
        prompts.add(key)
        ids.add(row['id'])
    if len(rows)!=678 or len({r['family'] for r in rows if r['kind']!='original'})!=36:
        raise ValueError('Unexpected coverage')
    random.Random(2026).shuffle(rows)
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    file = out/'candidate.jsonl'
    file.write_bytes(b''.join((json.dumps(r,ensure_ascii=False)+'\n').encode() for r in rows))
    info = dict(base=BASE,examples=len(rows),source_sha256=original['sha256'],sha256=digest(file),
                targets=len({r['target'] for r in rows}),kinds=dict(Counter(r['kind'] for r in rows)),
                disciplines=dict(Counter(r['target'].split(':')[0] for r in rows)),
                added_families=36,excluded=original['excluded'],semantic_review=False,
                training_started=False)
    (out/'manifest.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    return info


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    print(json.dumps(assemble(parser.parse_args().output),indent=2))
