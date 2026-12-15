"""Evidence-based practice planning and bounded model-assisted teaching."""
import asyncio
from .athena_adaptive import SKILLS
from .logos_reasoning import solve
from .contracts import ModelRequest
from .providers import ProviderError
from .science import digest,canonical

def learning_plan(athena,owner,minutes=20):
    if type(minutes) is not int or not 5<=minutes<=60:raise ValueError("Practice duration must be 5–60 minutes")
    profile=athena.profile(owner)
    ready=[r for r in profile["skills"] if r["prerequisites_ready"]]
    ready.sort(key=lambda r:(not r["review_due"],r["signal"]=="retention_evidence",r["attempts_recent"],r["skill"]))
    slots=min(4,max(1,minutes//5),len(ready))
    selected=ready[:slots]
    tasks=[]
    for i,r in enumerate(selected):
        duration=minutes//slots+(1 if i<minutes%slots else 0)
        level=2 if r["distinct_correct"]>=2 else 1
        tasks.append({"skill":r["skill"],"title":r["title"],"level":level,"minutes":duration,
                      "reason":"review_due" if r["review_due"] else "consolidation",
                      "activity":"unaided_attempt_then_feedback",
                      "mastery_certified":False})
    data={"minutes":minutes,"activities":tasks,"profile_scope":profile["scope"],
          "intelligence_measured":False,"automatic_training":False}
    return data|{"report_sha256":digest(data)}

METHODS={
    "kinetic_energy":["Mettre la masse en kg et la vitesse en m/s.","Élever la vitesse au carré.","Multiplier par la masse, puis diviser par deux."],
    "series_power":["Additionner les résistances en série.","Calculer le courant par la loi d'Ohm.","Multiplier la tension par le courant."],
    "weighted_mean":["Multiplier chaque moyenne par son effectif.","Additionner les résultats.","Diviser par l'effectif total."],
    "linear_equation":["Soustraire le terme constant aux deux membres.","Diviser les deux membres par le coefficient non nul.","Vérifier par substitution."],
}

async def tutor(goal,inputs,mode="hint",provider=None,*,allow_model=False):
    if mode not in ("hint","worked_example"):raise ValueError("Invalid teaching mode")
    r=solve(goal,inputs)
    result={"goal":goal,"mode":mode,"method":METHODS[goal],"unit":r["unit"],
            "answer":r["answer"] if mode=="worked_example" else None,
            "solver_report_sha256":r["report_sha256"],
            "model_status":"disabled","model_reflection":None,"model_content_verified":False}
    # Never send exercise answers to a model for hint-only mode.
    # The only accepted model contribution is selection of a predefined reflection prompt.
    options=["Quelle opération faut-il effectuer en premier ?","Comment vérifier les unités ?","Comment contrôler ton résultat ?"]
    if allow_model is True and provider is not None:
        prompt="Choose one pedagogical reflection question. Return only its index 0, 1 or 2.\n"+canonical({"goal":goal,"mode":mode,"options":options})
        try:
            response=await asyncio.wait_for(provider.generate(ModelRequest(prompt,8)),timeout=15)
            value=response.text.strip()
            if value not in ("0","1","2"):result["model_status"]="rejected"
            else:
                result["model_status"]="bounded_selection"
                result["model_reflection"]=options[int(value)]
        except (ProviderError,TimeoutError,AttributeError,TypeError,ValueError):
            result["model_status"]="unavailable"
    elif allow_model is True:result["model_status"]="not_configured"
    return result|{"report_sha256":digest(result)}
