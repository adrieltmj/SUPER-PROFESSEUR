"""Owner-scoped delayed transfer evidence from existing Socratic projects."""
from .athena_socratic import PROJECTS
from .science import digest

def assess(socratic,owner,project_ids):
    if not isinstance(project_ids,list) or not 1<=len(project_ids)<=12 or any(not isinstance(i,str) or not 1<=len(i)<=80 for i in project_ids) or len(set(project_ids))!=len(project_ids):
        raise ValueError("Expected distinct project identifiers")
    projects=[]
    for ident in project_ids:
        row=socratic.get(owner,ident)
        if row["phase"]!="completed":raise ValueError("Completed projects required")
        projects.append({"id":ident,"project":row["project"],
                         "guided_first_try_without_hint":row["guided_first_try_without_hint"],
                         "transfer_correct":row["transfer_correct"]})
    by_kind={}
    for kind in PROJECTS:
        group=[r for r in projects if r["project"]==kind]
        if group:
            by_kind[kind]={"completed":len(group),"transfer_correct":sum(r["transfer_correct"] for r in group),
                           "all_guided_first_try_without_hint":sum(r["guided_first_try_without_hint"]==3 for r in group)}
    # Deliberately require all submitted projects to meet the criterion, plus distinct contexts.
    signal=len(by_kind)>=3 and all(r["transfer_correct"] and r["guided_first_try_without_hint"]==3 for r in projects)
    data={"projects":projects,"by_project_type":by_kind,"distinct_contexts":len(by_kind),
          "signal":"bounded_transfer_evidence" if signal else "more_practice_or_evidence_needed",
          "selection_scope":"user_selected_completed_projects","selection_bias_excluded":False,
          "external_assistance_monitored":False,"general_autonomy_certified":False,"mastery_certified":False}
    return data|{"report_sha256":digest(data)}
