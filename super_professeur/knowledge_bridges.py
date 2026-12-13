"""Experimental, source-linked interdisciplinary learning paths.

Edges are manually authored teaching connections, not inferred causal claims.
Only exact editorial document revisions support the authored links.
"""
from collections import deque
from dataclasses import dataclass
from .knowledge import SEEDS

@dataclass(frozen=True)
class Bridge:
    left: str
    right: str
    kind: str
    explanation: str
    limitation: str

BRIDGES=(
    Bridge("math-gradient","ai-gradient-descent","mathematical_application",
           "Le gradient de la fonction de perte indique une direction locale de croissance ; la descente de gradient utilise la direction opposée pour ajuster les paramètres.",
           "Un déplacement fini ou une fonction non convexe ne garantit pas une diminution à chaque étape ni un optimum global."),
    Bridge("math-chain","ai-backpropagation","mathematical_application",
           "La rétropropagation applique la règle de dérivation des fonctions composées pour calculer les dérivées de la perte par rapport aux paramètres.",
           "Le calcul des gradients ne démontre ni généralisation ni compréhension du modèle."),
    Bridge("ai-backpropagation","ai-gradient-descent","method_sequence",
           "La rétropropagation fournit les gradients dont un optimiseur peut se servir pour ajuster les paramètres.",
           "La rétropropagation et la mise à jour des paramètres sont deux opérations distinctes."),
    Bridge("stats-error-metric","ai-loss","mathematical_application",
           "Une mesure d'erreur peut définir une fonction de perte pour guider l'apprentissage.",
           "La métrique d'évaluation finale peut différer de la perte optimisée."),
    Bridge("stats-sample-design","ai-dataset-splits","method_analogy",
           "La conception de l'échantillonnage et la séparation des données influencent la portée des conclusions tirées d'une évaluation.",
           "Séparer les données ne garantit ni représentativité ni absence de fuite."),
    Bridge("math-derivative","math-gradient","mathematical_extension",
           "Le gradient rassemble les dérivées partielles d'une fonction multivariable et généralise la notion de variation locale.",
           "Cette interprétation directionnelle suppose les conditions de différentiabilité adaptées."),
    Bridge("math-derivative","physics-speed","mathematical_application",
           "La dérivée temporelle de la position donne la vitesse instantanée lorsque la trajectoire est dérivable.",
           "La vitesse instantanée n'est pas en général la vitesse moyenne."),
    Bridge("physics-force","eng-static","physical_application",
           "L'équilibre statique d'un solide exige notamment que la résultante des forces externes soit nulle.",
           "Il faut aussi vérifier les moments, les contraintes et la stabilité ; la résultante nulle seule ne suffit pas."),
    Bridge("eng-static","robot-dof","method_analogy",
           "L'analyse des contraintes mécaniques et des coordonnées indépendantes aide à décrire les configurations possibles d'un mécanisme.",
           "Les conditions d'équilibre statique ne déterminent pas à elles seules le nombre de degrés de liberté."),
    Bridge("physics-first-law","bio-atp","physical_application",
           "Les transformations énergétiques associées au métabolisme et à l'ATP doivent respecter les bilans d'énergie.",
           "Un organisme est un système ouvert ; la première loi seule ne prédit pas les voies biochimiques ni leur vitesse."),
    Bridge("bio-photosynthesis","env-carbon","physical_application",
           "La fixation du carbone lors de la photosynthèse est un flux du cycle biogéochimique du carbone.",
           "Elle ne représente qu'une partie des échanges et ne détermine pas seule le bilan global."),
    Bridge("astro-spectrum","quant-photon","physical_application",
           "La relation entre fréquence et énergie d'un photon aide à interpréter les différences énergétiques des rayonnements observés.",
           "Un spectre complet exige également un modèle de la source, de la propagation et de la mesure."),
    Bridge("astro-redshift","cosmo-expansion","measurement_connection",
           "Les décalages spectraux des galaxies, associés à des mesures de distance, renseignent sur l'expansion cosmologique.",
           "Les mouvements locaux et les effets gravitationnels peuvent aussi produire des décalages spectraux."),
    Bridge("neuro-synapse","cog-encoding","method_analogy",
           "La transmission synaptique est un mécanisme neuronal pertinent pour étudier les processus de mémoire.",
           "La description d'une synapse isolée ne suffit pas à expliquer l'encodage d'un souvenir."),
    Bridge("elec-capacitance","elecgen-inductance","comparison",
           "Le condensateur et l'inductance stockent de l'énergie dans des champs électrique et magnétique respectivement.",
           "Leurs relations constitutives diffèrent ; ils ne sont pas interchangeables."),
    Bridge("elecgen-faraday","elec-kirchhoff","physical_application",
           "L'induction électromagnétique précise pourquoi la description des tensions d'une maille doit tenir compte des forces électromotrices induites.",
           "La règle usuelle de somme des tensions suppose un modèle de circuit approprié."),
    Bridge("research-falsifiability","logic-modus-tollens","method_analogy",
           "Une prédiction incompatible avec une observation peut conduire à réexaminer l'ensemble des prémisses qui impliquaient cette prédiction.",
           "Une expérience ne réfute pas nécessairement l'hypothèse principale isolément ; les hypothèses auxiliaires et les mesures comptent."),
    Bridge("research-transparency","phil-testimony","method_analogy",
           "La documentation des méthodes et des sources aide à évaluer les connaissances transmises par des tiers.",
           "La transparence ne garantit pas la vérité ni l'indépendance du témoignage."),
)

EXPECTED={d.id:d.digest for d in SEEDS}
MAX_HOPS=3
MAX_DOCS=1000

def eligible_documents(docs):
    latest={}
    seen={}
    for n,doc in enumerate(docs,1):
        if n>MAX_DOCS:raise ValueError("Corpus exceeds bridge budget")
        key=(doc.id,doc.revision)
        if key in seen and seen[key]!=doc.digest:
            raise ValueError("Conflicting document revisions")
        seen[key]=doc.digest
        if doc.id not in latest or doc.revision>latest[doc.id].revision:
            latest[doc.id]=doc
    return {ident:d for ident,d in latest.items() if d.status=="curated_reference"}

def connect(docs,start,end,max_hops=MAX_HOPS):
    if type(max_hops) is not int or not 1<=max_hops<=MAX_HOPS:
        raise ValueError("Invalid path bound")
    if not isinstance(start,str) or not isinstance(end,str) or start==end:
        raise ValueError("Distinct concept identifiers required")
    current=eligible_documents(docs)
    if start not in current or end not in current:
        raise LookupError("Concept unavailable")
    graph={ident:[] for ident in current}
    for bridge in BRIDGES:
        a,b=bridge.left,bridge.right
        if a in current and b in current and current[a].digest==EXPECTED[a] and current[b].digest==EXPECTED[b]:
            graph[a].append((b,bridge))
            graph[b].append((a,bridge))
    queue=deque([(start,[],[start])])
    visited={start}
    while queue:
        ident,edges,path=queue.popleft()
        if ident==end:
            domains=sorted({current[i].domain for i in path})
            return {"status":"editorial_path","concepts":[current[i].public() for i in path],
                    "connections":[{"left":e.left,"right":e.right,"kind":e.kind,
                                    "explanation":e.explanation,"limitation":e.limitation,
                                    "source_digests":[current[e.left].digest,current[e.right].digest]}
                                   for e in edges],
                    "domains":domains,"interdisciplinary":len(domains)>1,
                    "scientific_inference_verified":False,"independently_validated":False}
        if len(edges)>=max_hops:continue
        for neighbor,edge in sorted(graph[ident],key=lambda x:x[0]):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor,edges+[edge],path+[neighbor]))
    return {"status":"insufficient_connection","concepts":[],"connections":[],"domains":[],
            "interdisciplinary":False,"scientific_inference_verified":False,"independently_validated":False}

def overview(docs):
    current=eligible_documents(docs)
    active=[e for e in BRIDGES if all(i in current and current[i].digest==EXPECTED[i] for i in (e.left,e.right))]
    return {"active_bridges":len(active),"cross_domain_bridges":sum(current[e.left].domain!=current[e.right].domain for e in active),
            "domains":sorted({current[i].domain for e in active for i in (e.left,e.right)}),
            "scope":"editorial_connections_not_proofs","independently_validated":False}
