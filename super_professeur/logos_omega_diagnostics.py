"""OMEGA development error analysis with exact scoring and bounded feedback.

Distinguish observable output errors, not inferred mental states. Never inspect
audit answers for curriculum selection. No model calls or automatic training.
"""
from collections import Counter
from .logos_omega_foundation import suite,parse,expected,DOMAINS,LANGS,digest

CATEGORIES=("unobserved","empty_output","invalid_format","wrong_value","correct")
FEEDBACK={
    "fr":{
        "unobserved":"Évaluer cette compétence avant de conclure.",
        "empty_output":"Vérifier la disponibilité et la limite de génération.",
        "invalid_format":"Produire une valeur finale exacte et son unité attendue.",
        "wrong_value":"Revoir la méthode et contrôler les étapes du calcul.",
        "correct":"Consolider par un exercice différent."},
    "en":{
        "unobserved":"Evaluate this skill before drawing a conclusion.",
        "empty_output":"Check availability and the generation limit.",
        "invalid_format":"Provide an exact final value and the expected unit.",
        "wrong_value":"Review the method and check each calculation step.",
        "correct":"Consolidate with a different exercise."}
}

def classify(row,raw,*,observed):
    if not observed:
        return "unobserved"
    if type(raw) is not str or len(raw)>4096:
        raise ValueError("Invalid raw output")
    if not raw.strip():
        return "empty_output"
    v=parse(raw,row["domain"])
    if v is None:
        return "invalid_format"
    return "correct" if v==expected(row["domain"],row["parameters"]) else "wrong_value"

def analyze(predictions):
    rows=suite()["development"]
    if type(predictions) is not dict or not set(predictions)<={r["id"] for r in rows}:
        raise ValueError("Only known development IDs permitted")
    cells={d+":"+l:dict.fromkeys(CATEGORIES,0) for d in DOMAINS for l in LANGS}
    errors=[]
    for row in rows:
        observed=row["id"] in predictions
        category=classify(row,predictions.get(row["id"]),observed=observed)
        cells[row["domain"]+":"+row["language"]][category]+=1
        if observed:
            errors.append({"id":row["id"],"domain":row["domain"],"language":row["language"],
                           "category":category,"feedback":FEEDBACK[row["language"]][category]})
    priorities={}
    for k,c in cells.items():
        n=sum(c[x] for x in CATEGORIES if x!="unobserved")
        numeric=c["wrong_value"]+c["correct"]
        priorities[k]={"observed":n,
                       "correctness_on_observed":c["correct"]/n if n else None,
                       "correctness_on_parsed":c["correct"]/numeric if numeric else None,
                       "format_failure_rate":c["invalid_format"]/n if n else None,
                       "empty_output_rate":c["empty_output"]/n if n else None,
                       "suggested_focus":("collect_evidence" if not n else
                                          "runtime_and_output" if c["empty_output"]>max(c["wrong_value"],c["invalid_format"]) else
                                          "method_and_arithmetic" if c["wrong_value"] else
                                          "answer_format" if c["invalid_format"] else
                                          "consolidation" if c["correct"] else "runtime_and_output")}
    return {"suite_sha256":digest(rows),"cells":cells,"priorities":priorities,"observations":errors,
            "uses_audit_for_training":False,"causal_diagnosis":False,"automatic_training":False}

def compare(before,after):
    """Compare same observed IDs only. Never treat missing outputs as improvements."""
    if type(before) is not dict or type(after) is not dict or set(before)!=set(after) or not before:
        raise ValueError("Identical nonempty observed development IDs required")
    b=analyze(before);a=analyze(after)
    old={r["id"]:r["category"] for r in b["observations"]}
    new={r["id"]:r["category"] for r in a["observations"]}
    transitions=Counter((old[k],new[k]) for k in old)
    return {"observed":len(old),"transitions":[{"before":x,"after":y,"count":n}
            for (x,y),n in sorted(transitions.items())],
            "gains":sum(old[k]!="correct" and new[k]=="correct" for k in old),
            "losses":sum(old[k]=="correct" and new[k]!="correct" for k in old),
            "newly_parseable_wrong":sum(old[k]=="invalid_format" and new[k]=="wrong_value" for k in old),
            "before":b["priorities"],"after":a["priorities"],"automatic_promotion":False}
