"""Worked problems for ADRIEL. The export contains the tested Python functions."""
import argparse
from collections import Counter
from hashlib import sha256
import inspect
import json
from pathlib import Path
import random
import tempfile
from .adriel_enriched import assemble, digest, fingerprint, generate, TARGETS


def lower_bound(values, x):
    lo, hi = 0, len(values)
    while lo < hi:
        mid = (lo + hi) // 2
        if values[mid] < x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def shortest(graph, start, end):
    from collections import deque
    queue = deque([start])
    parent = {start: None}
    while queue:
        u = queue.popleft()
        if u == end:
            path = [u]
            while u != start:
                u = parent[u]
                path.append(u)
            return path[::-1]
        for v in graph.get(u, ()):
            if v not in parent:
                parent[v] = u
                queue.append(v)
    return None


def schedule(tasks):
    from collections import deque
    pending = {t: set(deps) for t, deps in tasks.items()}
    children = {t: [] for t in tasks}
    for t, deps in pending.items():
        for dep in deps:
            if dep not in tasks:
                raise ValueError('Prérequis inconnu')
            children[dep].append(t)
    ready = deque(t for t in tasks if not pending[t])
    result = []
    while ready:
        t = ready.popleft()
        result.append(t)
        for child in children[t]:
            pending[child].remove(t)
            if not pending[child]:
                ready.append(child)
    if len(result) != len(tasks):
        raise ValueError('Cycle')
    return result


def windows(values, k):
    from collections import deque
    if not 1 <= k <= len(values):
        raise ValueError('Taille invalide')
    q, result = deque(), []
    for i, v in enumerate(values):
        while q and q[0] <= i - k:
            q.popleft()
        while q and values[q[-1]] <= v:
            q.pop()
        q.append(i)
        if i >= k - 1:
            result.append(values[q[0]])
    return result


def pack(items, budget):
    if budget < 0:
        raise ValueError('Budget négatif')
    best = [0] * (budget + 1)
    for cost, value in items:
        if cost <= 0:
            raise ValueError('Coût non positif')
        for b in range(budget, cost - 1, -1):
            best[b] = max(best[b], best[b-cost] + value)
    return best[budget]


def running_stats(stream):
    n, mean, m2 = 0, 0.0, 0.0
    for x in stream:
        n += 1
        delta = x - mean
        mean += delta / n
        m2 += delta * (x - mean)
    if n < 2:
        raise ValueError('Deux observations requises')
    return mean, m2 / (n - 1)


CODE = [
    (lower_bound, 'Trouve dans une liste triée croissante le premier indice de valeur au moins égale à x, ou la longueur si aucun indice ne convient.',
     'Les indices avant lo sont exclus car trop petits. Ceux à partir de hi conviennent. En cas d’égalité, conserver mid comme borne droite préserve la première occurrence. Temps logarithmique et espace constant.'),
    (shortest, 'Dans un graphe orienté non pondéré donné par listes de voisins, renvoie un plus court chemin entre deux sommets ou None. Les sommets sont hachables.',
     'La file explore les distances par ordre croissant. Le premier parent enregistré suffit pour remonter le chemin. Marquer dès l’insertion évite les cycles. Temps O(V + E), mémoire auxiliaire O(V).'),
    (schedule, 'Un dictionnaire associe chaque tâche à ses prérequis. Produis un ordre valide, ignore les dépendances répétées et distingue prérequis absent et cycle.',
     'Une tâche devient disponible quand son dernier prérequis est retiré. Si des tâches restent bloquées sans tâche disponible, remonter leurs dépendances finit par rencontrer un cycle. Temps moyen et espace O(V + E).'),
    (windows, 'Renvoie en temps linéaire le maximum de chaque fenêtre de k éléments consécutifs dans une liste. Rejette les tailles entières impossibles.',
     'La file conserve des indices croissants dont les valeurs décroissent. Une valeur plus récente au moins aussi grande domine l’ancienne et expire plus tard. Chaque indice entre et sort au plus une fois. Mémoire auxiliaire O(k).'),
    (pack, 'Des projets de coûts entiers positifs et de valeurs entières peuvent être choisis une fois chacun. Maximise la valeur sous un budget entier non négatif B avec O(B) de mémoire.',
     'Après chaque projet, best[b] est la meilleure valeur sous le plafond b. Parcourir b en descendant garantit que best[b-cost] provient de l’étape précédente. En montant on pourrait réutiliser le projet. Temps O(nB).'),
    (running_stats, 'Calcule en un passage la moyenne et la variance corrigée d’un flux de nombres sans le stocker. Rejette les flux trop courts.',
     'La mise à jour de Welford maintient la somme des carrés des écarts autour de la moyenne courante. Le produit emploie l’ancienne puis la nouvelle moyenne. Divise par n − 1. Temps O(n), espace O(1).')
]

# Each case has its own explicit task, reasoning and conclusion.
CASES = """reason|precedence|management:4|A dure 3 jours. B et C durent 5 et 4 jours après A. D dure 2 jours après B et C. Une seule tâche peut être raccourcie de 2 jours. Laquelle choisir pour finir au plus tôt ?|La durée initiale est 3 + max(5,4) + 2 = 10 jours. Réduire B ramène la branche dominante à 4 jours, soit 9 jours au total. Réduire C laisse 10 jours. Réduire A ou D donne 8 jours si une durée nulle est admise. Si toute tâche doit garder une durée positive, seule A atteint 8 jours.
reason|logic|philosophy:5|Une seule des trois affirmations est vraie. A dit « B est vraie ». B dit « C est fausse ». C dit « A et B sont fausses ». Détermine les valeurs et prouve l’unicité.|A et B ont la même valeur. Si elles étaient vraies, au moins deux affirmations seraient vraies. Elles sont donc fausses. C est vraie puisque A et B sont fausses. Avec C vraie, le contenu de B est bien faux. Le seul triplet est (faux, faux, vrai).
reason|assignment|industrial:3|Deux machines doivent recevoir chacune une tâche. Les durées sur M1 sont 2 h pour X et 4 h pour Y. Sur M2 elles sont 3 h pour X et 12 h pour Y. Minimiser la durée totale écoulée en démarrant ensemble. Pourquoi le choix local échoue-t-il ?|Affecter X à la plus rapide M1 impose Y sur M2, soit max(2,12) = 12 h. L’autre affectation donne max(4,3) = 4 h. Ces deux cas épuisent les possibilités. Le gain local de 1 h sur X coûte 8 h sur Y.
reason|partition|industrial:3|Répartis les tâches indivisibles de durées 8, 7, 6, 5 et 4 heures entre deux équipes identiques pour minimiser l’heure de fin. Justifie l’optimalité.|La charge totale vaut 30 h. Deux équipes ne peuvent finir avant 15 h. La partition 8 + 7 et 6 + 5 + 4 donne exactement 15 h à chacune. La borne inférieure est atteinte.
reason|inconsistent|mathematics:2|Un magasin prétend avoir vendu 18 cahiers à 3 ou 5 jetons pour un total de 73 jetons. Retrouve les quantités ou explique pourquoi cela échoue.|Avec x cahiers à 5 jetons, la recette vaut 54 + 2x. Elle est paire pour tout entier x. Or 73 est impair. L’équation donne x = 9,5, impossible pour des cahiers entiers. Il faut vérifier la recette ou les tarifs.
reason|routing|industrial:3|Des routes orientées ont les coûts A→B 2, A→C 5, B→C 1, B→D 7 et C→D 3. Quel itinéraire minimise le coût de A à D ? Que devient le minimum si B→C ferme ?|Les trois chemins coûtent 9 via B seul, 8 via C seul et 6 via B puis C. Le minimum vaut 6. Après fermeture, seuls les deux premiers subsistent et le minimum passe à 8.
proof|odd_sum|mathematics:6|Démontre par récurrence que la somme des n premiers entiers impairs positifs vaut n² pour n ≥ 1.|Pour n = 1, la somme vaut 1. Supposons la formule vraie au rang n. Le prochain impair est 2n + 1. La nouvelle somme vaut n² + 2n + 1 = (n + 1)². La propriété se transmet donc à chaque entier positif.
proof|irrational|mathematics:6|Démontre que la racine carrée de 2 est irrationnelle. Précise le rôle de la fraction irréductible.|Supposons √2 = p/q sous forme irréductible avec q positif. Alors p² = 2q² est pair. Un entier impair a un carré impair, donc p = 2k. En substituant, q² = 2k², donc q est pair aussi. Le facteur commun 2 contredit l’irréductibilité.
proof|pigeonhole|mathematics:6|Pourquoi parmi 13 entiers quelconques deux ont-ils une différence divisible par 12 ? Donne un exemple montrant que 12 entiers ne suffisent pas toujours.|La division par 12 ne produit que 12 restes possibles. Deux des 13 entiers ont donc le même reste r. Leur différence (12a + r) − (12b + r) est un multiple de 12. Les entiers de 0 à 11 ont tous des restes distincts, ce qui établit la borne.
proof|converse|mathematics:6|Un élève affirme que si une suite de nombres réels a ses différences successives qui tendent vers zéro, alors elle converge. Examine cette affirmation.|Prends uₙ = √n. La différence vaut 1/(√(n+1) + √n) et tend vers zéro, tandis que √n tend vers l’infini. En revanche, si uₙ converge vers L, les différences tendent bien vers L − L = 0. La condition est nécessaire mais insuffisante.
proof|minimum|mathematics:6|Pour x strictement positif, démontre sans dériver que x + 9/x admet un minimum et détermine quand il est atteint.|Soustrais 6 et réduis au même dénominateur. Il reste (x − 3)²/x, positif ou nul car x est positif. L’égalité exige x = 3, valeur admise qui donne 6. La borne est donc atteinte et le minimiseur est unique.
proof|continuity|mathematics:5|Sur les fonctions continues de [0,1] avec la norme uniforme, prouve que l’application f ↦ f(1) − f(0) est linéaire continue et calcule sa norme.|La linéarité découle de celle de chaque évaluation. L’inégalité triangulaire donne la valeur absolue de f(1) − f(0) ≤ 2‖f‖∞. Cela établit la continuité et majore la norme par 2. La fonction f(x) = 2x − 1 a norme 1 et donne 2. La norme de l’application vaut donc 2.
research|ablation|ai:6|Un nouveau composant améliore le score sur deux graines mais le dégrade sur une troisième. Les écarts sont +4, +3 et −1 points. Comment juger son apport ?|La moyenne des écarts vaut +2 points. Conserve les trois résultats et leurs signes. Compare avec et sans le composant à budget, données et graines appariés. Fixe à l’avance la métrique et le nombre de répétitions, puis mesure la dispersion des écarts. Trois essais ne suffisent pas à garantir un gain reproductible sur de nouvelles données.
research|bias|physics:6|Un capteur affiche 2, 12 et 22 pour trois références exactes 0, 10 et 20. Propose une hypothèse d’étalonnage et un test qui pourrait la contredire.|Les trois écarts valent +2. Le modèle lecture = référence + 2 prédit une lecture de 17 pour une référence indépendante de 15. Fixe une tolérance selon l’incertitude instrumentale avant l’essai. Répète à plusieurs valeurs dans un ordre aléatoire. Un écart systématique dépendant de la référence fragiliserait le modèle à décalage constant.
research|sampling|ecology:6|Une équipe compte 40 observations en 10 heures avant et 54 en 18 heures après un aménagement. Peut-elle conclure à une hausse d’abondance ?|Le comptage brut augmente, mais le taux passe de 4 à 3 observations par heure, soit une baisse de 25 %. La détectabilité peut changer. Comparer des sites témoins et aménagés aux mêmes périodes, à effort et méthode comparables. Les taux observés ne suffisent pas à quantifier un effet causal sur l’abondance.
research|cross_over|psychology:6|Tous les élèves utilisent la méthode A lundi puis B vendredi. Les notes augmentent de 6 points. Propose un plan permettant de distinguer méthode et effet d’ordre.|Le passage du temps et la répétition du test sont confondus avec la méthode. Répartis aléatoirement les élèves entre les ordres AB et BA avec des épreuves de difficulté comparable. Analyse séparément période, ordre et méthode. Si l’apprentissage persiste, privilégie des groupes parallèles randomisés avec une mesure initiale.
research|energy_trial|energy:6|Un atelier passe de 900 à 840 kWh et de 300 à 240 pièces. L’équipe annonce une amélioration énergétique. Quelle hypothèse tester avant de l’accepter ?|La consommation totale diminue de 60 kWh. Par pièce, elle passe de 3 à 3,5 kWh, soit environ +16,7 %. Une charge fixe répartie sur moins de pièces peut expliquer une partie du changement. Comparer des périodes de production équivalente et estimer séparément charge fixe et coût marginal. Le seul total ne démontre aucun gain d’efficacité.
research|leakage|statistics:6|Une validation répartit au hasard 1 000 mesures de 50 appareils entre apprentissage et test. Le score vaut 98 %. Comment vérifier la généralisation à des appareils inédits ?|Des mesures d’un même appareil peuvent se retrouver des deux côtés. Séparer les appareils par identifiant avant tout ajustement, y compris la normalisation. Réserver des appareils jamais utilisés pour le réglage. Comparer les scores par appareil et leur dispersion. Une baisse révèle une dépendance possible aux appareils connus, sans identifier à elle seule le mécanisme."""


def records():
    for fn,task,explanation in CODE:
        yield 'python',fn.__name__,'computing:3',task+' Écris la solution en Python et justifie sa complexité.',(
            '~~~python\n'+inspect.getsource(fn).strip()+'\n~~~\n'+explanation)
    for line in CASES.splitlines():
        yield tuple(line.split('|'))


def build_advanced(out):
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)/'source'
        prior = assemble(source)
        rows = [json.loads(s) for s in (source/'candidate.jsonl').read_text(encoding='utf8').splitlines()]
    families = set()
    counts = Counter()
    for kind,name,target,q,a in records():
        family = 'advanced-'+name
        if family in families or target not in TARGETS or not a.strip():
            raise ValueError(name)
        families.add(family)
        counts[kind]+=1
        rows.append(dict(id=sha256(q.encode()).hexdigest(),target=target,kind=kind,family=family,
                         messages=[dict(role='system',content='Tu es ADRIEL, professeur IA. Justifie ta réponse et précise les limites de tes conclusions.'),
                                   dict(role='user',content=q),dict(role='assistant',content=a)]))
    corpus = generate()
    excluded = {fingerprint(x['prompt']) for split in ('validation','holdout') for x in corpus[split]}
    texts = [r['messages'][1]['content'] for r in rows]
    if (counts != dict.fromkeys(('python','reason','research','proof'),6)
            or len({r['id'] for r in rows})!=len(rows)
            or len({' '.join(t.casefold().split()) for t in texts})!=len(rows)
            or any(fingerprint(t.splitlines()[0]) in excluded for t in texts)):
        raise ValueError('Coverage or separation failed')
    random.Random(310).shuffle(rows)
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
    print(json.dumps(build_advanced(parser.parse_args().output),indent=2))
