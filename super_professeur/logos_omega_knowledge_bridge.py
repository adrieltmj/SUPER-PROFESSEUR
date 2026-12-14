"""Connect scoped OMEGA retrieval to the existing verified teacher transport.

Only repository-authored rules and exact regenerated TRAIN examples are
returned. External documentary claims and evaluation examples never enter.
"""
from .logos_omega_retrieval import context
from .logos_teacher_bridge import DOMAINS,bank,packet,receive
from .logos_omega_knowledge import digest

def lesson_request(query,*,language="fr",examples=3,max_chars=1800):
    if type(examples) is not int or not 1<=examples<=8:
        raise ValueError("Invalid example budget")
    result=context(query,language=language,max_chars=max_chars)
    if result["status"]!="matched":
        return {"status":result["status"],"knowledge_context":[],"lessons":[],
                "packet":None,"automatic_promotion":False}
    concept=result["matches"][0]["concept_id"]
    pool=[r for r in bank("train") if r["topic"]==concept and r["language"]==language] if concept in DOMAINS else []
    if not pool:
        return {"status":"context_only","knowledge_context":result["context"],
                "lessons":[],"packet":None,"automatic_promotion":False}
    selected=[pool[i*len(pool)//examples] for i in range(examples)]
    data=packet(selected)
    admission=receive(data)
    if admission["quarantine"] or admission["accepted"]!=selected:
        raise RuntimeError("Teacher admission failed")
    return {"status":"verified_template_lessons","concept_id":concept,
            "knowledge_context":result["context"],"context_sha256":digest(result["context"]),
            "lessons":admission["accepted"],"packet":data,
            "external_validation":False,"training_performed":False,
            "automatic_promotion":False}
