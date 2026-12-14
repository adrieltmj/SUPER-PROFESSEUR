"""Bounded, verifier-guided correction for the two LOGOS V3 arithmetic families.

The caller explicitly provides an inference backend. No training, provisioning,
external API configuration or automatic promotion happens in this module.
"""
from .contracts import ModelRequest
from .providers import ProviderError
from .logos_reasoning_pilot import curriculum
from .logos_reasoning_verifier import verify

MAX_ATTEMPTS=3
TOKENS_PER_ATTEMPT=96
MAX_REQUESTED_TOKENS=288

def _trusted_question(row):
    if type(row) is not dict:
        raise ValueError("Expected a curriculum row")
    trusted={r["id"]:r for rows in curriculum().values() for r in rows}
    if trusted.get(row.get("id"))!=row:
        raise ValueError("Unrecognized question")
    return trusted[row["id"]]

def _feedback(status,lang):
    messages={
        "fr":{
            "invalid":"Le calcul précédent contient une erreur. Repars des opérandes de la question, vérifie chaque égalité et la valeur finale.",
            "unsupported":"Le format précédent ne permet pas de vérifier le calcul. Écris une seule ligne de calcul suivie d'une ligne Réponse : valeur."
        },
        "en":{
            "invalid":"The preceding calculation contains an error. Recompute from the question operands and check every equality and the final value.",
            "unsupported":"The previous format could not be verified. Write one calculation line followed by a line Answer: value."
        }
    }
    return messages[lang][status]

async def correct(student,row,*,max_attempts=2,token_budget=192):
    """Try at most three generations; never insert expected answers into prompts.

    Requested output-token budget is not a measured compute, input-token,
    elapsed-time or billing cap. Backend execution must be independently bounded.
    """
    row=_trusted_question(row)
    if type(max_attempts) is not int or not 1<=max_attempts<=MAX_ATTEMPTS:
        raise ValueError("Invalid attempt limit")
    if type(token_budget) is not int or not 1<=token_budget<=MAX_REQUESTED_TOKENS:
        raise ValueError("Invalid requested token budget")
    attempts=[]
    requested=0
    feedback=""
    stop="attempt_limit"
    for _ in range(max_attempts):
        remaining=token_budget-requested
        if remaining<16:
            stop="token_budget"
            break
        allowance=min(TOKENS_PER_ATTEMPT,remaining)
        prompt=row["prompt"]
        if feedback:
            prompt+="\n"+feedback
        requested+=allowance
        try:
            response=await student.generate(ModelRequest(prompt,allowance))
        except ProviderError:
            attempts.append({"status":"provider_error","requested_tokens":allowance})
            stop="provider_error"
            break
        raw=response.text
        checked=verify(row,raw)
        attempts.append({**checked,"raw":raw if type(raw) is str and len(raw)<=4096 else None,
                         "requested_tokens":allowance})
        if checked["trace_certified"]:
            return {"question_id":row["id"],"status":"verified","answer":raw,
                    "attempts":attempts,"requested_output_tokens":requested,
                    "stop_reason":"verified","training_performed":False,"automatic_promotion":False}
        # Feedback is categorical; no prior generated text or teacher answer is injected.
        feedback=_feedback(checked["status"],row["language"])
    return {"question_id":row["id"],"status":"unverified","answer":None,
            "attempts":attempts,"requested_output_tokens":requested,
            "stop_reason":stop,"training_performed":False,"automatic_promotion":False}
