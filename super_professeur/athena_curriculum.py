"""Structured courses with explicit prerequisites and practical learning objectives."""
from .athena_adaptive import SKILLS
from .science import digest

TRACKS={
    "mathematics":("arithmetic","equations"),
    "physics":("arithmetic","equations","speed","energy"),
    "electricity":("arithmetic","electricity"),
    "computing":("arithmetic","algorithm"),
    "general":tuple(SKILLS),
}
OBJECTIVES={
    "arithmetic":("Additionner des quantités rationnelles.","Vérifier les dénominateurs et les ordres de grandeur."),
    "equations":("Isoler une inconnue par transformations réversibles.","Vérifier la solution par substitution."),
    "speed":("Relier distance, durée et vitesse moyenne.","Distinguer moyenne des vitesses et vitesse moyenne globale."),
    "energy":("Calculer une énergie cinétique classique.","Comparer les énergies en conservant les unités."),
    "electricity":("Appliquer la loi d'Ohm dans un modèle idéal.","Comparer des montages résistifs par calcul."),
    "algorithm":("Décomposer un calcul en opérations.","Compter les opérations de boucles imbriquées."),
}

def course(athena,owner,track,minutes_per_session=20):
    if not isinstance(track,str) or track not in TRACKS or type(minutes_per_session) is not int or not 10<=minutes_per_session<=60:
        raise ValueError("Invalid course configuration")
    profile={r["skill"]:r for r in athena.profile(owner)["skills"]}
    modules=[]
    for skill in TRACKS[track]:
        title,prereqs=SKILLS[skill]
        row=profile[skill]
        modules.append({"skill":skill,"title":title,"prerequisites":list(prereqs),
            "objectives":list(OBJECTIVES[skill]),"minutes":minutes_per_session,
            "recommended_level":2 if row["distinct_correct"]>=2 else 1,
            "prerequisites_ready":row["prerequisites_ready"],"review_due":row["review_due"],
            "activities":["explain_method","guided_practice","unaided_practice","delayed_transfer"],
            "exercise_route":"/v3/athena/exercises","mastery_certified":False})
    data={"track":track,"modules":modules,"estimated_minutes":minutes_per_session*len(modules),
          "scope":"bounded_prerequisite_curriculum","accreditation":False,"intelligence_measured":False}
    return data|{"report_sha256":digest(data)}
