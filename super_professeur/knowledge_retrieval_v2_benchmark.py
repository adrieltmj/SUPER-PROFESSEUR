"""New cross-domain diagnostic with no supplied subject labels.

All questions authored in-repository, no independent scientific evaluation.
"""
import json
from .knowledge import SEEDS
from .knowledge_retrieval_benchmark import CASES as OLD_CASES, NEGATIVES as OLD_NEGATIVES, baseline
from .knowledge_retrieval_candidate import rank_documents as v1
from .knowledge_retrieval_v2 import rank_documents as v2

CASES=(
 ("math-taylor","Approximer exponentielle près de zéro par un polynôme à partir des dérivées."),
 ("physics-damping","Pourquoi l'amplitude décroît-elle dans un oscillateur avec frottement visqueux ?"),
 ("python-tuples","Un tuple contenant une liste est-il totalement immuable ?"),
 ("research-preregistration","Définir les critères d'analyse avant d'observer les données."),
 ("stats-binomial","Nombre de succès dans des essais de Bernoulli indépendants de même probabilité."),
 ("chem-ideal-gas","Relation PV=nRT entre température absolue, pression et volume."),
 ("bio-translation","Comment les ribosomes lisent-ils les codons d'ARN messager ?"),
 ("astro-exoplanet","Détecter une planète par la diminution périodique de luminosité de son étoile."),
 ("earth-aquifer","Formation géologique qui stocke et transmet l'eau souterraine."),
 ("ai-backpropagation","Comment calculer les gradients d'une fonction de perte en utilisant la règle des fonctions composées ?"),
 ("logic-counterexample","Réfuter une proposition universelle avec un seul exemple contraire."),
 ("neuro-glia","Quel type de cellules produit la myéline autour des axones ?"),
 ("econ-elasticity","Variation relative de la quantité demandée rapportée à la variation relative du prix."),
 ("eng-stress","Calcul de la contrainte normale moyenne par effort axial et surface."),
 ("algo-topological","Ordonner les sommets d'un graphe acyclique en respectant les arêtes orientées."),
 ("env-phosphorus","Cycle du phosphore : altération des roches, absorption et sédimentation."),
 ("quant-debroglie","Longueur d'onde associée à la quantité de mouvement d'une particule."),
 ("rel-length","Pourquoi la longueur longitudinale mesurée change-t-elle avec la vitesse relative ?"),
 ("elec-parallel","Calculer la résistance équivalente quand les conductances s'additionnent."),
 ("robot-dof","Nombre minimal de coordonnées indépendantes pour décrire une configuration robotique."),
 ("cog-semantic","Différence entre souvenirs d'événements vécus et connaissances générales."),
 ("hist-galileo","Observations télescopiques des phases de Vénus et des satellites de Jupiter."),
 ("cosmo-darkmatter","Composante de nature microscopique inconnue expliquant des effets gravitationnels galactiques."),
 ("elecgen-lenz","Quel est le sens du courant induit par rapport à la variation du flux magnétique ?"),
 ("health-homeostasis","Régulation dynamique du milieu intérieur par rétroaction négative."),
 ("ling-inflection","Modifier un mot pour exprimer nombre, personne ou temps sans créer un nouveau lexème."),
 ("phil-testimony","Comment évaluer la compétence des sources de témoignages ?"),
)
NEGATIVES=("Cette chose, explique-la.","Peux-tu m'aider ?","Qu'est-ce que cela signifie ?",
           "Donne-moi la définition de zenthorax.","Je voudrais savoir ce que signifie drimolax.",
           "Que veut dire le mot qivorlen ?","Merci, explique ceci.","Et alors ?")
def run():
    docs=list(SEEDS)
    def ids(fn,q,d=None):
        if fn is baseline:return fn(docs,q,d)
        return [x["document"]["id"] for x in fn(docs,q,d)]
    engines={"original":baseline,"v1":v1,"v2":v2}
    def evaluate(cases,negatives,with_domain=False):
        records=[]
        for row in cases:
            expected,domain,query=row if with_domain else (row[0],None,row[1])
            records.append({"expected":expected,"query":query,"domain":domain,
                            **{name:ids(fn,query,domain) for name,fn in engines.items()}})
        neg=[{"query":q,**{name:ids(fn,q) for name,fn in engines.items()}} for q in negatives]
        summary={name:{"top1":sum(bool(r[name]) and r[name][0]==r["expected"] for r in records),
                       "top3":sum(r["expected"] in r[name] for r in records),
                       "abstentions":sum(not r[name] for r in neg)} for name in engines}
        lost=[r["expected"] for r in records if r["v1"] and r["v1"][0]==r["expected"] and (not r["v2"] or r["v2"][0]!=r["expected"])]
        return {"positive_cases":len(records),"negative_cases":len(neg),"scores":summary,
                "lost_v1_top1":lost,"records":records,"negative_records":neg}
    historical=evaluate(OLD_CASES,OLD_NEGATIVES,True)
    cross_domain=evaluate(CASES,NEGATIVES)
    checks={}
    for name,result in (("historical",historical),("cross_domain",cross_domain)):
        a,b=result["scores"]["v1"],result["scores"]["v2"]
        checks[name+"_no_lost_top1"]=not result["lost_v1_top1"]
        checks[name+"_top3_no_decline"]=b["top3"]>=a["top3"]
        checks[name+"_abstention_no_decline"]=b["abstentions"]>=a["abstentions"]
    checks["cross_domain_gain"]=cross_domain["scores"]["v2"]["top1"]>cross_domain["scores"]["v1"]["top1"]
    return {"historical":historical,"cross_domain":cross_domain,"checks":checks,
            "diagnostic_gate":all(checks.values()),"automatic_promotion":False,
            "training_performed":False,"independent_validation":False}

if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,indent=2))
