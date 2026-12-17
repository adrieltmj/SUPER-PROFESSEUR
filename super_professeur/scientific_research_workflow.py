"""Bounded reproducible research workflow; no automatic scientific publication."""
from .scientific_tool_registry import execute

def polynomial_research(training,holdout,reproduction,*,max_degree=5):
    from .genesis_advanced_discovery import points
    datasets=[points(rows) for rows in (training,holdout,reproduction)]
    coordinates=[{x for x,y in rows} for rows in datasets]
    if any(coordinates[i]&coordinates[j] for i in range(3) for j in range(i+1,3)):
        raise ValueError("research partitions must be disjoint")
    if len(reproduction)<3:
        raise ValueError("insufficient reproduction sample")
    receipt=execute("genesis.discover",{"training":training,"holdout":holdout,"max_degree":max_degree})
    result=receipt["result"]
    report={"receipts":[receipt],"status":result["status"],
            "external_review_required":True,"novelty_verified":False,
            "teaching_as_fact_authorized":False}
    if result["status"]!="heldout_consistent":
        return report
    check=execute("veritas.reproduce",{"coefficients":result["coefficients"],"observations":reproduction})
    report["receipts"].append(check)
    report["status"]="candidate_reproduced_on_supplied_data" if check["result"]["passed"]==check["result"]["total"] else "candidate_rejected"
    report["coefficients"]=result["coefficients"]
    return report
