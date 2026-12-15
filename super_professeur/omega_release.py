"""Release qualification is deliberately fail closed; no automatic publication."""
import argparse
import json
import re
from .science import digest

REQUIRED=("software_ci","browser_integration","backup_restore","linux_executable","windows_executable",
          "macos_executable","android_native","independent_security_review","independent_scientific_review",
          "neural_model_qualification","pedagogical_outcomes","distribution_rights")
def checklist(commit,evidence):
    if not isinstance(commit,str) or not re.fullmatch("[a-f0-9]{40}",commit) or not isinstance(evidence,dict) or not set(evidence)<=set(REQUIRED):
        raise ValueError("Expected commit and known evidence fields")
    rows=[]
    for name in REQUIRED:
        value=evidence.get(name)
        if value is None:status="missing";reference=None
        else:
            if not isinstance(value,dict) or set(value)!={"status","commit","reference"} or value["status"] not in ("passed","failed","pending") or value["commit"]!=commit or not isinstance(value["reference"],str) or not 1<=len(value["reference"].strip())<=300:
                raise ValueError("Evidence must be bound to this candidate")
            status=value["status"];reference=value["reference"]
        rows.append({"criterion":name,"declared_status":status,"reference":reference})
    data={"commit":commit,"criteria":rows,"declared_passed":sum(r["declared_status"]=="passed" for r in rows),
          "total":len(rows),"missing_or_failed":[r["criterion"] for r in rows if r["declared_status"]!="passed"],
          "all_declarations_passed":all(r["declared_status"]=="passed" for r in rows),
          "external_evidence_verified":False,"publication_authorized":False,
          "release_status":"manual_independent_review_required","automatic_publication":False}
    return data|{"report_sha256":digest(data)}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("commit");a=p.parse_args()
    print(json.dumps(checklist(a.commit,{}),indent=2))
if __name__=="__main__":main()
