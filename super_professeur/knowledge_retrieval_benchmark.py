"""Compare experimental retrieval with the existing method on fixed editorial queries.

These are newly authored diagnostic questions, not independent external validation.
No learned parameters, no automatic deployment, and no scientific accuracy score.
"""
import json
from .knowledge import SEEDS, terms
from .knowledge_retrieval_candidate import rank_documents

CASES=(
 ("math-equations","mathématiques","Comment retrouver une inconnue dans ax+b=c ?"),
 ("physics-buoyancy","physique","Pourquoi un objet immergé subit une poussée vers le haut ?"),
 ("python-generators","informatique","Comment yield produit des valeurs à la demande ?"),
 ("research-triangulation","recherche","Pourquoi comparer plusieurs méthodes indépendantes qui convergent ?"),
 ("stats-bayes","statistiques","Calculer une probabilité conditionnelle à partir de la probabilité initiale et de la vraisemblance."),
 ("chem-catalyst","chimie","Accélérer une réaction sans changer sa constante d'équilibre."),
 ("bio-replication","biologie","Comment chaque double hélice conserve un brin parental ?"),
 ("astro-parallax","astronomie","Distance stellaire à partir du déplacement apparent annuel en secondes d'arc."),
 ("earth-seismic-waves","sciences de la Terre","Différence entre ondes de compression et de cisaillement pendant un séisme."),
 ("ai-overfitting","intelligence artificielle","Overfitting : erreurs faibles sur entraînement mais fortes sur données nouvelles."),
 ("logic-modus-tollens","logique","De P implique Q et non Q, déduire non P."),
 ("neuro-rest","neurosciences","Origine du potentiel membranaire au repos et gradients ioniques."),
 ("econ-opportunity","économie","Valeur de la meilleure alternative abandonnée."),
 ("eng-young","ingénierie","Rapport entre contrainte et déformation élastique linéaire."),
 ("algo-bfs","algorithmique","BFS avec une file pour explorer les distances en nombre d'arêtes."),
 ("env-carbon","sciences environnementales","Échanges de carbone entre atmosphère, sols, océans et organismes."),
 ("quant-wavefunction","physique quantique","Module carré et densité de probabilité de position."),
 ("rel-time","relativité","Durée propre d'une horloge en mouvement à vitesse constante."),
 ("elec-rc","électronique","Charge exponentielle d'un condensateur avec constante de temps RC."),
 ("robot-inverse","robotique","Retrouver les coordonnées articulaires à partir d'une pose souhaitée."),
 ("cog-interference","psychologie cognitive","Différence entre oubli proactif et rétroactif."),
 ("hist-kepler","histoire des sciences","Orbites elliptiques établies en utilisant les observations de Tycho Brahe."),
 ("cosmo-cmb","cosmologie","Rayonnement fossile proche d'un corps noir à 2,7 K."),
 ("elecgen-transformer","génie électrique","Rapport des tensions selon le nombre de spires."),
 ("health-gas-exchange","physiologie humaine","Diffusion entre alvéoles et sang selon les pressions partielles."),
 ("ling-allophone","linguistique","Variantes phonétiques sans contraste lexical."),
 ("phil-gettier","philosophie","Croyance vraie justifiée par hasard : difficulté soulevée par Gettier."),
)
NEGATIVES=("Explique le zorbax quivellion.","Donne une définition de flurmex.","Comment fonctionne le vralpion ?","Pourquoi ?","Explique cette notion.","Qu'est-ce que le traxulon ?")

def baseline(docs,query,domain=None,limit=3):
    q=terms(query)
    ranked=[]
    for doc in docs:
        if doc.status!="curated_reference" or domain and doc.domain!=domain:
            continue
        score=3*len(q&terms(doc.title))+len(q&terms(doc.body))+len(q&terms(doc.domain))
        if score:ranked.append((score,doc.id))
    return [ident for _,ident in sorted(ranked,key=lambda x:(-x[0],x[1]))[:limit]]

def run():
    docs=list(SEEDS)
    records=[]
    for expected,domain,query in CASES:
        old=baseline(docs,query,domain)
        new=[x["document"]["id"] for x in rank_documents(docs,query,domain)]
        records.append({"query":query,"domain":domain,"expected":expected,"baseline":old,"candidate":new})
    negatives=[{"query":query,"baseline":baseline(docs,query),
                "candidate":[x["document"]["id"] for x in rank_documents(docs,query)]} for query in NEGATIVES]
    def summary(key):
        return {"top1":sum(bool(r[key]) and r[key][0]==r["expected"] for r in records),
                "top3":sum(r["expected"] in r[key] for r in records),
                "negative_abstentions":sum(not r[key] for r in negatives)}
    b,c=summary("baseline"),summary("candidate")
    lost=[r["expected"] for r in records if r["baseline"] and r["baseline"][0]==r["expected"] and (not r["candidate"] or r["candidate"][0]!=r["expected"])]
    return {"positive_cases":len(records),"negative_cases":len(negatives),"baseline":b,"candidate":c,
            "lost_baseline_top1":lost,"diagnostic_gate":not lost and c["top1"]>b["top1"] and c["top3"]>=b["top3"] and c["negative_abstentions"]>=b["negative_abstentions"],
            "scope":"editorial in-repository diagnostic, domain given, not independent",
            "training_performed":False,"automatic_promotion":False,"records":records,"negatives":negatives}

if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,indent=2))
