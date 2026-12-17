"""Structured multi-tool orchestration; no certification or neural training."""
import hashlib
import json
from .scientific_tool_registry import catalog, execute

def _digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()).hexdigest()

def validate_plan(steps):
    if not isinstance(steps,list) or not 1<=len(steps)<=12:
        raise ValueError("invalid plan size")
    allowed={t["ident"]:t for t in catalog() if not t["network"]}
    seen=set()
    for step in steps:
        if not isinstance(step,dict) or set(step)-{"id","tool","arguments","depends_on","correction"} or not {"id","tool","arguments","depends_on"}<=set(step):
            raise ValueError("invalid step")
        ident=step["id"]
        if not isinstance(ident,str) or not 1<=len(ident)<=80 or ident in seen:
            raise ValueError("invalid step identifier")
        deps=step["depends_on"]
        if not isinstance(deps,list) or any(not isinstance(d,str) or d not in seen for d in deps):
            raise ValueError("dependencies must refer to earlier steps")
        if not isinstance(step["tool"], str) or step["tool"] not in allowed:
            raise ValueError("tool not allowed")
        spec=allowed[step["tool"]]
        for args in [step["arguments"]]+([step["correction"]] if "correction" in step else []):
            if not isinstance(args,dict) or not set(spec["required"])<=args.keys() or not args.keys()<=set(spec["required"]+spec["optional"]):
                raise ValueError("invalid arguments")
            if len(json.dumps(args,allow_nan=False).encode())>100000:
                raise ValueError("arguments exceed budget")
        seen.add(ident)
    return {"step_count":len(steps),"plan_sha256":_digest(steps),"network_authorized":False}

def recommend_tools(category):
    if not isinstance(category,str) or not 1<=len(category)<=80:
        raise ValueError("invalid category")
    return {"tools":[t for t in catalog() if not t["network"] and t["category"]==category],
            "method":"category_filter","neural_selection_verified":False}

def execute_plan(steps,*,allow_execution=False,continue_if=None):
    if allow_execution is not True:
        raise PermissionError("explicit execution permission required")
    meta=validate_plan(steps)
    outcomes={}
    journal=[]
    for step in steps:
        ident=step["id"]
        row={"id":ident,"tool":step["tool"],"attempts":[]}
        if any(outcomes[d]!="executed" for d in step["depends_on"]):
            row["status"]="dependency_blocked"
        else:
            attempts=[step["arguments"]]
            if "correction" in step:
                attempts.append(step["correction"])
            row["status"]="failed"
            for args in attempts:
                if continue_if is not None and continue_if() is not True:
                    row["status"]="suspended"
                    break
                try:
                    receipt=execute(step["tool"],args)
                except (ValueError,TypeError,ArithmeticError) as exc:
                    row["attempts"].append({"input_sha256":_digest(args),"error":type(exc).__name__})
                    continue
                except Exception as exc:
                    row["attempts"].append({"input_sha256":_digest(args),"error":type(exc).__name__})
                    break
                row["attempts"].append({"receipt":receipt})
                row["status"]="executed"
                break
        outcomes[ident]=row["status"]
        journal.append(row)
    report={**meta,"journal":journal,"status":"execution_complete" if all(v=="executed" for v in outcomes.values()) else "execution_incomplete",
            "scientific_claim_certified":False,"independent_review_required":True,"training_authorized":False,
            "note":"Execution success does not imply a scientific result is true; corrections are supplied by the operator."}
    report["report_sha256"]=_digest(report)
    return report

def summarize_report(report):
    if not isinstance(report,dict) or not isinstance(report.get("journal"),list) or len(report["journal"])>12:
        raise ValueError("invalid report")
    body=dict(report)
    expected=body.pop("report_sha256",None)
    if expected!=_digest(body):
        raise ValueError("report integrity mismatch")
    return {"status":report["status"],"steps":[{"id":r["id"],"tool":r["tool"],"status":r["status"],"attempt_count":len(r["attempts"])} for r in report["journal"]],
            "report_sha256":expected,"scientific_claim_certified":False,"independent_review_required":True}
