"""Engineering lessons and reproducible design exercises for the ADRIEL candidate."""
import argparse
from collections import Counter
import hashlib
import inspect
import json
from pathlib import Path
import random
import tempfile
from .adriel_advanced import build_advanced, digest, generate, fingerprint, TARGETS


def append_event(event, history=None):
    if history is None:
        history = []
    history.append(event)
    return history


def callbacks(names):
    return [lambda name=name: name for name in names]


def transpose(rows):
    return [list(column) for column in zip(*rows, strict=True)]


def allocate(total, n):
    if type(total) is not int or type(n) is not int or total < 0 or n <= 0:
        raise ValueError('Entiers hors domaine')
    q, r = divmod(total, n)
    return [q + int(i < r) for i in range(n)]


def batches(stream, size):
    from itertools import islice
    if type(size) is not int or size <= 0:
        raise ValueError('Taille invalide')
    it = iter(stream)
    while batch := list(islice(it, size)):
        yield batch


def reconcile(events):
    latest = {}
    seen = {}
    for key, version, value in events:
        pair = (key, version)
        if pair in seen and seen[pair] != value:
            raise ValueError('Versions incompatibles')
        seen[pair] = value
        if key not in latest or version > latest[key][0]:
            latest[key] = (version, value)
    return latest


def atomic_json(path, data):
    import json
    import os
    import tempfile
    from pathlib import Path
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(json.dumps(data, allow_nan=False).encode('utf8'))
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def reserve(db, sku, quantity):
    if type(quantity) is not int or quantity <= 0:
        raise ValueError('Quantité invalide')
    with db:
        result = db.execute(
            'UPDATE stock SET units=units-? WHERE sku=? AND units>=?',
            (quantity, sku, quantity))
        return result.rowcount == 1


CODE = [
('debug',append_event,'Un journal Python défini avec history=[] partage des événements entre sessions. Corrige-le en conservant la mutation volontaire de toute liste fournie.',
 'La valeur par défaut est créée une seule fois. Une sentinelle None crée une liste par appel. Un test sur la vérité de history remplacerait aussi une liste vide fournie explicitement.',
 "assert append_event('A') == ['A']\nassert append_event('B') == ['B']\nh = []\nassert append_event(1,h) is h"),
('debug',callbacks,'Des fonctions créées avec [lambda: name for name in names] retournent toutes le dernier nom. Corrige la capture en conservant des fonctions appelables sans argument.',
 'La fermeture lit le nom au moment de l’appel. Le paramètre par défaut enregistre la référence au moment de la création. Pour des objets mutables, leur contenu reste partagé.',
 "assert [f() for f in callbacks(['a','b'])] == ['a','b']"),
('debug',transpose,'La transposition par zip perd silencieusement des mesures si les lignes diffèrent en longueur. Fais échouer ce cas et renvoie des listes de colonnes en Python 3.10+.',
 'Le mode strict signale les longueurs différentes pendant la consommation. La compréhension force cette consommation avant le retour.',
 'assert transpose([[1,2],[3,4]]) == [[1,3],[2,4]]'),
('debug',allocate,'Arrondir séparément les parts de 10 crédits entre 3 élèves ne conserve pas le total. Répartis tout entier naturel entre n destinataires, avec un écart maximal de 1.',
 'La division euclidienne donne total = nq + r. Les r premiers reçoivent q + 1 et les autres q. Faire tourner la priorité entre sessions si la répartition se répète.',
 'assert allocate(10,3) == [4,3,3]'),
('engineering',batches,'Un flux de mesures potentiellement infini doit être traité par lots de taille positive. Évite de précharger le flux et garde le dernier lot incomplet.',
 'Un seul itérateur est consommé progressivement. Chaque lot nécessite une mémoire proportionnelle à sa taille. Le dernier appel ne produit rien si le flux est épuisé.',
 'assert list(batches(iter(range(5)),2)) == [[0,1],[2,3],[4]]'),
('engineering',reconcile,'Des messages (clé, version entière, valeur texte) arrivent dans le désordre. Garde la dernière version par clé et détecte tout conflit, même sur une ancienne version.',
 'Indexer toutes les paires clé-version détecte les conflits tardifs. Un second index conserve le maximum par clé. Temps moyen et mémoire O(n). La version doit être comparable au sein de chaque clé.',
 "assert reconcile([('a',2,'y'),('a',1,'x')]) == {'a':(2,'y')}"),
('engineering',atomic_json,'Publie un document JSON sur disque local sans exposer une écriture partielle aux lecteurs. Une erreur de sérialisation doit préserver le fichier précédent.',
 'Écris dans le même dossier puis remplace la destination en une opération atomique sur un système compatible. La synchronisation du fichier ne garantit pas la persistance du renommage après panne. Pour cela, il faut aussi synchroniser le répertoire lorsque la plateforme le permet.',
 "import tempfile, pathlib\nwith tempfile.TemporaryDirectory() as d:\n    p = pathlib.Path(d)/'x'\n    atomic_json(p, [1])\n    assert p.read_text() == '[1]'"),
('engineering',reserve,'En SQLite, réserve une quantité strictement positive sans séparer lecture et écriture. La table stock a une clé primaire sku et une colonne entière units. Utilise une connexion dédiée sans transaction en cours.',
 'Une seule mise à jour conditionnelle empêche le stock de passer sous zéro. Une ligne modifiée confirme la réservation. False regroupe les cas absent et insuffisant. Un verrou SQLite peut encore provoquer une exception.',
 "import sqlite3\ndb = sqlite3.connect(':memory:')\ndb.execute('CREATE TABLE stock(sku TEXT PRIMARY KEY, units INTEGER)')\ndb.execute(\"INSERT INTO stock VALUES ('a',3)\")\ndb.commit()\nassert reserve(db,'a',2) and not reserve(db,'a',2)\ndb.close()")
]

CASES = """architecture|offline|computing:5|Deux tablettes hors ligne corrigent la même réponse puis se reconnectent. Comment éviter qu’une correction disparaisse ?|Enregistrer chaque modification avec un identifiant unique et la révision parente. Le serveur déduplique les renvois. Si deux versions descendent de la même révision, conserver les deux et demander une résolution explicite. Tester les deux ordres de reconnexion et une répétition de chaque envoi. Les deux historiques doivent rester consultables.
architecture|outbox|computing:5|Une leçon est enregistrée en base mais une panne empêche l’envoi de sa notification. Comment rendre la reprise fiable ?|Écrire la leçon et un événement dans une même transaction locale. Un travailleur relit les événements en attente, publie puis marque chaque envoi confirmé. Une panne après publication peut créer un doublon. Le consommateur doit rendre le traitement idempotent à partir de l’identifiant de l’événement. Tester une panne avant puis après la confirmation.
architecture|migration|computing:4|Une application doit remplacer un champ de progression entier par un historique détaillé sans perdre les anciens comptes. Propose une migration réversible.|Ajouter la nouvelle table sans supprimer le champ initial. Importer un état de départ marqué comme synthétique pour chaque ancien compte, sans inventer de dates de réponses. Mettre à jour les deux représentations en transaction puis comparer les totaux. Basculer progressivement la lecture. En cas de divergence, revenir à l’ancienne lecture et conserver le journal pour analyse.
architecture|cache|computing:5|Un professeur révise une leçon pendant que des appareils conservent l’ancienne version en cache. Comment rendre les corrections reproductibles ?|Associer les réponses à la version exacte de l’énoncé et du barème. Conserver les anciennes versions immuables et publier un pointeur vers la plus récente. Une copie hors ligne doit signaler son âge. Valider qu’une ancienne réponse garde son barème initial et qu’une nouvelle session choisit la dernière version disponible.
experiment|drift|physics:6|Un instrument dérive linéairement. Les mesures successives A, B, B, A sont 10, 14, 16 et 16 unités à intervalles réguliers. Estime B moins A et justifie le plan.|La moyenne de A est 13 et celle de B est 15. L’écart vaut 2 unités. Les temps moyens des deux groupes coïncident, donc une dérive additive linéaire s’annule. Une courbure ou un effet de mémoire peut subsister. Répéter avec l’ordre inverse et surveiller un étalon.
experiment|regression|statistics:6|Une équipe reteste seulement les dix appareils ayant les erreurs les plus élevées. Les erreurs baissent après un réglage. Comment distinguer amélioration et régression vers la moyenne ?|Une erreur extrême contient parfois une fluctuation transitoire. Parmi les appareils sélectionnés, tirer au sort ceux qui sont réglés et garder un groupe témoin. Refaire les mesures dans les mêmes conditions, comparer les changements entre groupes et rapporter l’incertitude. Une baisse commune aux deux groupes ne suffit pas pour attribuer le gain au réglage.
experiment|runtime|computing:6|Une optimisation fait passer trois durées de 20, 21 et 100 ms à 18, 19 et 98 ms sur les mêmes entrées. Que peut-on publier ?|Les trois gains appariés valent 2 ms. Les réductions relatives sont environ 10 %, 9,52 % et 2,00 %. La réduction médiane est donc voisine de 9,52 %. Séparer préchauffage et mesure, alterner les versions, répéter sur une charge représentative et examiner les latences extrêmes. Trois entrées ne démontrent pas un gain universel.
experiment|factorial|industrial:6|Sur une ligne simulée, les débits sans modification, avec A seul, B seul et A+B valent 20, 24, 23 et 31 pièces par heure. Quelle interaction tester ?|L’addition des deux gains isolés prédit 20 + 4 + 3 = 27. L’interaction observée vaut 31 − 24 − 23 + 20 = 4 pièces par heure. Répéter les quatre conditions dans un ordre aléatoire en bloquant par équipe. Estimer la dispersion avant de conclure à une synergie.
design|counterweight|mechanical:6|Imagine une maquette de bras équilibré avec une masse mobile. Une masse de 2 unités est à 3 graduations du pivot. Comment prédire puis tester la position opposée d’une masse de 1,5 unité ?|Dans un modèle sans frottement avec un bras de masse négligeable, égaliser les moments donne 2 × 3 = 1,5 × d, donc d = 4 graduations. Proposer un curseur gradué et mesurer l’angle résiduel de part et d’autre de 4. Si l’équilibre est décalé, mesurer le moment du bras vide et tester la prédiction corrigée sur une autre masse.
design|adaptive|ai:6|Conçois une méthode pour que le tuteur choisisse entre donner un indice et montrer une solution. Comment établir qu’elle développe l’autonomie ?|Proposer un indice après une première erreur puis une explication après une seconde. Comparer par tirage au sort avec une solution immédiate à temps de travail comparable. Mesurer une semaine plus tard la réussite sans aide sur des problèmes inédits. Enregistrer aussi les abandons. Fixer avant le test le gain minimal jugé utile et conserver les résultats négatifs.
design|buffer|industrial:5|Propose un tampon entre deux postes simulés. Le premier livre 6 pièces par minute et le second en consomme 4 pendant 5 minutes. Quelle capacité évite le blocage sur cet intervalle ?|Dans un modèle de flux continu initialement vide, l’excès vaut 2 pièces par minute. Il faut 10 places supplémentaires après 5 minutes. Un tampon fini ne résout pas un excès permanent. Tester aussi une limitation du premier poste quand la file dépasse un seuil, en comparant débit et temps d’attente sur plusieurs durées.
design|energy|energy:6|Imagine une politique de mise en veille pour un appareil fictif consommant 8 W actif et 2 W en veille. Une transition complète coûte 30 J supplémentaires. Quand la tester ?|Sur t secondes, l’économie nette vaut (8 − 2)t − 30 joules. Le seuil est 5 secondes, avec gain strict au-delà. À 12 secondes, le gain prévu est 42 J. Comparer sur les mêmes traces d’inactivité une politique à seuil et une politique toujours active. Mesurer aussi le délai de réveil et les erreurs de prévision."""


def lessons():
    for kind,fn,task,explanation,example in CODE:
        answer = explanation+'\n~~~python\n'+inspect.getsource(fn).strip()+'\n\n'+example+'\n~~~'
        yield kind,fn.__name__,'computing:5' if fn is reconcile else 'computing:4',task+' Donne une solution Python avec un test.',answer
    for line in CASES.splitlines():
        yield tuple(line.split('|'))


def export(out):
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)/'advanced'
        prior = build_advanced(source)
        rows = [json.loads(s) for s in (source/'candidate.jsonl').read_text(encoding='utf8').splitlines()]
    counts = Counter()
    names = set()
    for kind,name,target,q,a in lessons():
        if name in names or target not in TARGETS or not a.strip():
            raise ValueError(name)
        names.add(name)
        counts[kind]+=1
        rows.append(dict(id=hashlib.sha256(q.encode()).hexdigest(),family='pro-'+name,
                         kind=kind,target=target,messages=[
                             dict(role='system',content='Tu es ADRIEL. Explique ta démarche, les hypothèses et les moyens de vérifier le résultat.'),
                             dict(role='user',content=q),dict(role='assistant',content=a)]))
    splits = generate()
    excluded = {fingerprint(r['prompt']) for split in ('validation','holdout') for r in splits[split]}
    texts = [r['messages'][1]['content'] for r in rows]
    if (counts!=dict.fromkeys(('engineering','debug','architecture','experiment','design'),4)
            or len({r['id'] for r in rows})!=len(rows)
            or len({' '.join(t.casefold().split()) for t in texts})!=len(rows)
            or any(fingerprint(t.splitlines()[0]) in excluded for t in texts)):
        raise ValueError('Coverage or separation failure')
    random.Random(723).shuffle(rows)
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    file = out/'candidate.jsonl'
    file.write_bytes(b''.join((json.dumps(r,ensure_ascii=False)+'\n').encode() for r in rows))
    info = dict(base=prior['base'],source_sha256=prior['sha256'],sha256=digest(file),
                examples=len(rows),new_cases=dict(counts),excluded=prior['excluded'],
                semantic_review=False,training_started=False)
    (out/'manifest.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    return info


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path)
    print(json.dumps(export(parser.parse_args().output),indent=2))
