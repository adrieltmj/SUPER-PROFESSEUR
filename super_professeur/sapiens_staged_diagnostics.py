"""Analyze trusted local staged-pilot outputs, without modifying model or evaluation keys."""
import argparse
from collections import Counter
import json
from pathlib import Path
from .sapiens_staged_training import curriculum,assess
from .sapiens_multitask_gpu import read_json
from .science import digest

def diagnose(outputs):
    _,_,heldout,plan=curriculum()
    if not isinstance(outputs,dict) or set(outputs)!={"before","after"}:raise ValueError("Expected before and after")
    for phase in ("before","after"):
        if not isinstance(outputs[phase],dict) or set(outputs[phase])!=set(heldout):raise ValueError("Invalid split set")
        for split,items in heldout.items():
            rows=outputs[phase][split]
            if not isinstance(rows,dict) or set(rows)!={r["id"] for r in items} or any(not isinstance(v,str) or len(v)>8192 for v in rows.values()):
                raise ValueError("Invalid output records")
    quality=assess(heldout,outputs["before"],outputs["after"])
    report={}
    for phase in ("before","after"):
        by_split={}
        for split,items in heldout.items():
            counts=Counter()
            correct={r["id"]:r[phase] for r in quality["splits"][split]["records"]}
            for row in items:
                value=outputs[phase][split][row["id"]].strip()
                if correct[row["id"]]:category="accepted"
                elif not value:category="empty"
                else:
                    try:
                        parsed=json.loads(value)
                        expected=json.loads(row["completion"])
                        category="structured_but_rejected" if isinstance(parsed,dict) and isinstance(expected,dict) and set(parsed)==set(expected) else "json_schema_mismatch"
                    except (ValueError,RecursionError):category="non_json_or_non_json_target"
                counts[category]+=1
            by_split[split]=dict(counts)
        report[phase]=by_split
    before=sum(r["before"] for r in quality["splits"].values())
    after=sum(r["after"] for r in quality["splits"].values())
    lost=sum(r["lost"] for r in quality["splits"].values())
    data={"output_sha256":digest(outputs),"plan_sha256":plan["plan_sha256"],"categories":report,"before_correct":before,"after_correct":after,"lost":lost,
          "measurable_gain":after>before,"pilot_quality_gate_passed":after>before and lost==0 and all(r["after"]>=8 for r in quality["splits"].values()),
          "format_categories_are_not_semantic_error_proof":True,"expert_quality_certified":False,"promotion_allowed":False}
    return data|{"report_sha256":digest(data)}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("outputs",type=Path)
    print(json.dumps(diagnose(read_json(p.parse_args().outputs,1024*1024)),indent=2))
if __name__=="__main__":main()
