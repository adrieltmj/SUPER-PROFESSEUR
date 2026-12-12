"""SAPIENS, ATHENA, VERITAS: bounded retrieval and pedagogical orchestration."""
from .knowledge import Knowledge

def teach(knowledge: Knowledge, topic: str, domain=None):
    docs=knowledge.search(topic,domain,limit=3)
    if not docs:
        return {"status":"insufficient_evidence","message":"Aucune référence pédagogique pertinente dans le corpus. Précise la notion ou ajoute une source vérifiée.","references":[],"next_action":"clarify"}
    return {"status":"curated_reference","topic":topic,
            "explanations":[{"text":d.body,"citation":d.id} for d in docs],
            "references":[{"id":d.id,"title":d.title,"source":d.source,"revision":d.revision,"sha256":d.digest,"status":d.status} for d in docs],
            "activity":"Reformule la notion avec tes propres mots, puis donne un exemple différent.",
            "next_action":"practice","mastery":"not_yet_verified",
            "limitations":"Résumés éditoriaux et références, pas validation scientifique indépendante ni génération neuronale."}

def research(knowledge: Knowledge, topic: str):
    docs=knowledge.search(topic,limit=5,teaching=False)
    return {"status":"research_plan","topic":topic,
            "references":[d.public() for d in docs],
            "steps":["Définir la question et les termes.","Examiner les sources et leurs méthodes.","Formuler une hypothèse falsifiable.","Définir données, contrôles et critères de réfutation.","Réaliser une expérience reproductible et documenter les incertitudes.","Soumettre les résultats à une vérification indépendante."],
            "claims_verified":False,"discovery":False,"internet_access":False}
