"""Paired V3 development gate. A synthetic gate is never model qualification."""
from collections import defaultdict
from .sapiens_curriculum import generate as v1
from .sapiens_curriculum_v2 import generate as v2
from .sapiens_curriculum_v3 import generate as v3, validate
from .sapiens_training import audit_report

MIN_PERCENT = 75
MAX_TRANSFER_GAP = 20

def suites():
    new=v3()
    validate(new)
    old1,old2=v1(),v2()
    return {"validation":new["validation"],"transfer":new["transfer"],
            "v1_validation":old1["validation"],"v1_transfer":old1["transfer"],
            "v2_validation":old2["validation"],"v2_transfer":old2["transfer"]}

def metrics(report,rows):
    if not audit_report(report,rows):
        raise ValueError("Raw outputs or aggregates failed integrity audit")
    groups=defaultdict(list)
    pairs=defaultdict(list)
    for row,record in zip(rows,report["records"]):
        for group in ("language:"+row["language"],"family:"+row["family"],
                      "family_language:"+row["family"]+":"+row["language"]):
            groups[group].append(record)
        if "pair_id" in row:
            pairs[row["pair_id"]].append(record)
    if any(len(pair)!=2 for pair in pairs.values()):
        raise ValueError("Incomplete contrast pair")
    return {"total":len(rows),"correct":report["correct"],"completed":report["completed"],
            "wrong_valid":report["candidates"]-report["correct"],
            "invalid_completed":report["completed"]-report["candidates"],
            "provider_failure":len(rows)-report["completed"],
            "groups":{name:{"total":len(items),"correct":sum(x["correct"] for x in items)}
                      for name,items in sorted(groups.items())},
            "pairs":{"total":len(pairs),"both_correct":sum(all(r["correct"] for r in pair)
                                                           for pair in pairs.values())}}

def at_least(correct,total,percent=MIN_PERCENT):
    return total>0 and 100*correct>=percent*total

def compare(baseline,candidate):
    """Reports must contain identical canonical cases, in order, for both models.

    Baseline identity and adapter provenance require separate verification.
    Historical suites are exposed regression diagnostics, not fresh holdouts.
    """
    cases=suites()
    if set(baseline)!=set(cases) or set(candidate)!=set(cases):
        raise ValueError("Expected all six frozen development suites")
    checks={}
    summaries={}
    for name,rows in cases.items():
        before,after=baseline[name],candidate[name]
        b,a=metrics(before,rows),metrics(after,rows)
        paired=list(zip(before["records"],after["records"]))
        gains=sum(not x["correct"] and y["correct"] for x,y in paired)
        losses=sum(x["correct"] and not y["correct"] for x,y in paired)
        checks[name+"_complete"]=b["completed"]==a["completed"]==len(rows)
        checks[name+"_no_case_regression"]=losses==0
        if name in ("validation","transfer"):
            checks[name+"_overall"]=at_least(a["correct"],a["total"])
            checks[name+"_all_subgroups"]=all(at_least(g["correct"],g["total"]) for g in a["groups"].values())
        if name=="validation":
            checks["contrast_pairs"]=at_least(a["pairs"]["both_correct"],a["pairs"]["total"])
        if name=="transfer":
            checks["transfer_gain"]=gains>0
        summaries[name]={"before":b,"after":a,"gains":gains,"losses":losses}
    val=summaries["validation"]["after"]
    tr=summaries["transfer"]["after"]
    gap_numerator=100*(val["correct"]*tr["total"]-tr["correct"]*val["total"])
    gap_denominator=val["total"]*tr["total"]
    checks["validation_transfer_gap"]=gap_numerator<=MAX_TRANSFER_GAP*gap_denominator
    return {"checks":checks,"suites":summaries,
            "validation_minus_transfer_pp":gap_numerator/gap_denominator,
            "development_gate_passed":all(checks.values()),
            "independent_qualification":False,"automatic_promotion":False,
            "scope":"synthetic development suites; gap is a warning, not proof of overfitting",
            "baseline_provenance_verified":False}
