"""V6 stage 04: verified wrong-method contrasts and conditional repetition audit."""
import json
from collections import Counter,defaultdict
from .sapiens_curriculum import digest
from .sapiens_independent import number,validate_hash
from .sapiens_indexed import inspect
from .sapiens import ReasoningError
from .sapiens_v4_cache import canonical
from .sapiens_v6_methods import generate as methods,grade_method

VERSION="v6-contrast-1"
FALLBACK=("N1*N2","N1+N2","N1-N2","N1/N2","N2/N1")

def compact(expr):
    return "".join(expr.split())

def wrong_completion(row,expression):
    """Reject only an executable alternative with a demonstrably wrong result."""
    if not isinstance(expression,str) or not expression.strip() or len(expression)>300:
        return None
    try:
        result=inspect(expression,row["question"])
        if result.get("status")!="candidate" or result.get("arithmetic_checked") is not True:
            return None
        value=number(result["answer"])
        if value==number(row["expected"]):return None
    except (ReasoningError,ValueError,TypeError,KeyError,ArithmeticError,RecursionError):
        return None
    return "EXPR: "+expression+"\nANSWER: "+str(value)

@canonical
def generate():
    rows=methods();groups=defaultdict(list)
    for row in rows:groups[row["group"]].append(row)
    pairs=[]
    for row in rows:
        options=[(p["expression"],"related_problem") for p in sorted(groups[row["group"]],key=lambda x:x["id"]) if p["id"]!=row["id"]]
        options.extend((expr,"generic_formula") for expr in FALLBACK)
        for expression,origin in options:
            rejected=wrong_completion(row,expression)
            if rejected is None:continue
            pair={**row,"origin":VERSION,"method_id":row["id"],"rejected":rejected,
                  "negative_expression":expression,"negative_origin":origin}
            pair.pop("id")
            pair["id"]=digest(pair)
            pairs.append(pair);break
    if len({p["method_id"] for p in pairs})!=len(pairs) or len({p["id"] for p in pairs})!=len(pairs):
        raise ValueError("Duplicate contrast")
    if not pairs or set(p["language"] for p in pairs)!={"en","fr"}:
        raise ValueError("Missing bilingual contrasts")
    return pairs

def audit(rows):
    if rows!=generate():raise ValueError("Noncanonical contrasts")
    for row in rows:
        if row["split"]!="train" or not grade_method(row,row["chosen"])["correct"] or wrong_completion(row,row["negative_expression"])!=row["rejected"]:
            raise ValueError("Invalid contrast")
        bad=grade_method(row,row["rejected"])
        if not bad["consistent"] or bad["answer_correct"] or bad["correct"]:
            raise ValueError("Rejected completion not demonstrably wrong")
    return {"pairs":len(rows),"source_methods":len(methods()),
            "unpaired_methods":len(methods())-len(rows),"languages":dict(Counter(r["language"] for r in rows)),
            "families":dict(Counter(r["family"] for r in rows)),
            "negative_origins":dict(Counter(r["negative_origin"] for r in rows)),
            "corpus_sha256":digest(rows),"equivalent_numeric_answers_rejected":False,
            "training_performed":False,"generalization_verified":False}

def repetition_report(rows,report,adapter_sha256):
    """Regrade canonical training-method observations, not reserved final data.
    Distinguish wrong repeated formulas from legitimate reuse; no diversity reward.
    """
    validate_hash(adapter_sha256)
    if rows!=methods():raise ValueError("Canonical method observations required")
    if not isinstance(report,dict) or report.get("suite_sha256")!=digest(rows) or report.get("adapter_sha256")!=adapter_sha256:
        raise ValueError("Observation identity mismatch")
    records=report.get("records")
    if not isinstance(records,list) or len(records)!=len(rows):raise ValueError("Incomplete observations")
    counts=Counter();expected=Counter();wrong=Counter();groups=defaultdict(list)
    totals=Counter()
    for row,obs in zip(rows,records):
        if not isinstance(obs,dict) or obs.get("id")!=row["id"] or obs.get("completed") is not True or not isinstance(obs.get("output"),str) or not obs["output"].strip() or len(obs["output"])>1024:
            raise ValueError("Invalid observation")
        output=obs["output"];grade=grade_method(row,output)
        ref=compact(row["expression"]);expected[ref]+=1
        for k,v in grade.items():totals[k]+=int(v)
        actual=None
        if grade["format_correct"]:
            actual=compact(output.strip().splitlines()[0][6:])
            counts[actual]+=1
            # Count only definitely numerically wrong repeated formulas.
            if wrong_completion(row,actual) is not None:wrong[actual]+=1
        groups[row["group"]].append((ref,actual,grade["correct"]))
    differing=0;collapsed=0;solved=0
    for group in groups.values():
        if len({ref for ref,_,_ in group})<2:continue
        differing+=1
        values=[actual for _,actual,_ in group]
        collapsed+=int(None not in values and len(set(values))==1)
        solved+=int(all(ok for _,_,ok in group))
    return {"total":len(rows),"scores":dict(totals),"reference_expression_counts":dict(expected),
            "observed_expression_counts":dict(counts),"numerically_wrong_expression_counts":dict(wrong),
            "wrong_repeated_expression_uses":sum(n for n in wrong.values() if n>1),
            "multiplication_uses":counts["N1*N2"],"multiplication_wrong_uses":wrong["N1*N2"],
            "groups_with_distinct_reference_methods":differing,"collapsed_groups":collapsed,
            "fully_correct_distinct_method_groups":solved,"training_observations_only":True,
            "independent_generalization_verified":False}

if __name__=="__main__":print(json.dumps(audit(generate()),indent=2))
