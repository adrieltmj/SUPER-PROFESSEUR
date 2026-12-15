"""Assess submitted reasoning certificates, not intelligence or personality."""
from .math_tools import rational
from .sapiens_symbolic import linear_proof
from .science import digest

def assess_equation(initial,steps,answer):
    if not isinstance(initial,list) or len(initial)!=3 or not isinstance(steps,list) or not 1<=len(steps)<=12:
        raise ValueError("Expected equation and 1–12 proof steps")
    a,b,c=map(rational,initial)
    if not a:raise ValueError("Assessment requires a unique solution")
    submitted=rational(answer)
    proof=linear_proof(initial,steps)
    valid_steps=sum(x["accepted"] for x in proof["steps"])
    correct=a*submitted+b==c
    complete=proof["verified"] and correct and rational(proof["solution"])==submitted
    feedback=[]
    if proof["status"]=="invalid_proof":feedback.append("Revoir la première transformation non valide.")
    elif proof["status"]=="valid_but_incomplete":feedback.append("Poursuivre les transformations jusqu'à isoler x.")
    if not correct:feedback.append("Vérifier le résultat par substitution.")
    if complete:feedback.append("La démarche et le résultat satisfont les contrôles.")
    data={"valid_steps":valid_steps,"submitted_steps":len(steps),"answer_correct":correct,
          "proof_status":proof["status"],"reasoning_certificate_complete":complete,
          "first_invalid_step":proof.get("failed_step"),"feedback":feedback,
          "scope":"linear_equation_certificate_only","external_assistance_monitored":False,
          "general_intelligence_measured":False,"mastery_certified":False}
    return data|{"report_sha256":digest(data)}
