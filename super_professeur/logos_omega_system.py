"""Integrated OMEGA learning cycle: verified data, adaptation, teaching and gates.

No credentials, remote calls, automatic training or automatic promotion.
All evaluation scores are recomputed from raw outputs on the declared suite.
"""
from collections import defaultdict
from fractions import Fraction
import json
import math
from pathlib import Path
import re
from .logos_omega_foundation import DOMAINS,LANGS,suite,evaluate,paired,digest,parse,expected
from .logos_omega_data import dataset,recompute,LEVELS
from .logos_omega_diagnostics import analyze
from .logos_omega_retrieval import context
from .logos_omega_knowledge import graph
from .sapiens_training import encode

MAX_EXAMPLES=192
MAX_TOKENS=65536
MODELS={"HuggingFaceTB/SmolLM2-135M-Instruct","HuggingFaceTB/SmolLM2-360M-Instruct",
        "Qwen/Qwen2.5-Math-1.5B-Instruct","Qwen/Qwen2.5-0.5B-Instruct","Qwen/Qwen2.5-1.5B-Instruct"}

def diagnosis(predictions):
    report=evaluate("development",predictions,mode="neural_only")
    cells=report["cells"]
    rows=suite()["development"]
    for key,cell in cells.items():
        domain,lang=key.split(":")
        observed=[r for r in rows if r["domain"]==domain and r["language"]==lang and r["id"] in predictions]
        n=len(observed)
        correct=sum(parse(predictions[r["id"]],domain)==expected(domain,r["parameters"]) for r in observed)
        cell.update(observed=n,unobserved=cell["total"]-n,observed_correct=correct,
                    observed_accuracy=correct/n if n else None,
                    learning_priority=(n-correct+1)/(n+2))
    return {"suite_sha256":report["suite_sha256"],"cells":cells,
            "worst_cell":report["worst_cell"],"selection_uses_audit":False}

def select(predictions,*,budget=108,replay_ids=()):
    if type(budget) is not int or not 36<=budget<=MAX_EXAMPLES:
        raise ValueError("Invalid lesson budget")
    if type(replay_ids) not in (list,tuple) or len(replay_ids)>budget-36 or len(set(replay_ids))!=len(replay_ids):
        raise ValueError("Invalid replay allocation")
    d=diagnosis(predictions)
    error_analysis=analyze(predictions)
    bank=list(dataset())
    by_id={r["id"]:r for r in bank}
    if len(by_id)!=len(bank) or not set(replay_ids)<=set(by_id):
        raise ValueError("Unknown or duplicate replay example")
    replay=[by_id[i] for i in replay_ids]
    used={r["id"] for r in replay}
    groups=defaultdict(list)
    for r in bank:
        if r["id"] not in used:
            groups[(r["topic"],r["language"],r["level"])].append(r)
    # Every topic/language/difficulty gets at least one new example.
    keys=sorted(groups)
    quota={k:1 for k in keys}
    for _ in range(budget-len(replay)-len(keys)):
        k=max(keys,key=lambda k:((d["cells"][k[0]+":"+k[1]]["learning_priority"]+.1)/(quota[k]+1),-keys.index(k)))
        quota[k]+=1
    new=[]
    for k in keys:
        # Prefer alternating source families, then spread by stable case ID.
        buckets=defaultdict(list)
        for r in groups[k]:
            buckets[r["source"]].append(r)
        queues=[sorted(v,key=lambda r:r["id"]) for _,v in sorted(buckets.items())]
        count=quota[k]
        for j in range(count):
            pool=queues[j%len(queues)]
            idx=(j//len(queues))*len(pool)//math.ceil(count/len(queues))
            new.append(pool[idx])
    rows=replay+new
    if len(rows)!=budget or len({r["id"] for r in rows})!=budget:
        raise RuntimeError("Selection integrity failure")
    return {"rows":rows,"diagnosis":d,"error_priorities":error_analysis["priorities"],"new_examples":len(new),"replay_examples":len(replay),
            "curriculum_sha256":digest(rows),"training_performed":False}

def neural_plan(selection,*,model,revision,license,epochs=1,rank=16,learning_rate=.0001,
                token_budget=32768,tokenizer=None):
    if model not in MODELS or type(revision) is not str or not re.fullmatch("[0-9a-f]{40}",revision):
        raise ValueError("Model and immutable revision required")
    if license not in ("apache-2.0","mit"):
        raise ValueError("License review required")
    if type(epochs) is not int or not 1<=epochs<=3 or type(rank) is not int or rank not in (8,16,32):
        raise ValueError("Invalid neural configuration")
    if type(learning_rate) not in (int,float) or not 1e-5<=learning_rate<=5e-4:
        raise ValueError("Invalid learning rate")
    if type(token_budget) is not int or not 1<=token_budget<=MAX_TOKENS:
        raise ValueError("Invalid token budget")
    rows=selection["rows"]
    if not 36<=len(rows)<=MAX_EXAMPLES or digest(rows)!=selection["curriculum_sha256"]:
        raise ValueError("Selection digest mismatch")
    trusted={r["id"]:r for r in dataset()}
    if len({r["id"] for r in rows})!=len(rows) or any(trusted.get(r["id"])!=r for r in rows):
        raise ValueError("Unverified training row")
    plan={"model":model,"revision":revision,"license":license,"algorithm":"lora_sft",
          "rank":rank,"alpha":2*rank,"learning_rate":learning_rate,"epochs":epochs,
          "examples":len(rows),"curriculum_sha256":selection["curriculum_sha256"],
          "token_budget":token_budget,"input_tokens":None,"supervised_tokens":None,
          "padded_training_tokens":None,"batch_size":4,
          "training_performed":False,"automatic_promotion":False,"ready_to_execute":False}
    if tokenizer is not None:
        encoded=[encode(tokenizer,r) for r in rows]
        lengths=[len(x) for x,y in encoded]
        actual=sum(lengths)*epochs
        padded=sum(max(lengths[i:i+4])*len(lengths[i:i+4]) for i in range(0,len(lengths),4))*epochs
        if padded>token_budget:
            raise ValueError("Padded token budget exceeded")
        plan.update(input_tokens=actual,padded_training_tokens=padded,
                    supervised_tokens=sum(sum(v!=-100 for v in y) for x,y in encoded)*epochs,
                    ready_to_execute=True)
    return plan

def explain(query,*,language="fr",level=1,examples=1,exclude_problem_ids=()):
    if type(level) is not int or level not in LEVELS or type(examples) is not int or not 1<=examples<=3:
        raise ValueError("Invalid teaching request")
    c=context(query,language=language)
    if c["status"]!="matched":
        return {"status":c["status"],"lessons":[]}
    concept=c["matches"][0]["concept_id"]
    excluded=set(exclude_problem_ids)
    rows=[r for r in dataset() if r["topic"]==concept and r["language"]==language and r["level"]==level
          and r["canonical_problem_id"] not in excluded][:examples] if concept in DOMAINS else []
    # Practice does not reveal the solution; review is separately explicit.
    return {"status":"lesson" if rows else ("practice_exhausted" if concept in DOMAINS and excluded else "concept_only"),"concept":concept,
            "context":c["context"],"level":level,
            "lessons":[{"id":r["id"],"question":r["prompt"],"prerequisites":r["prerequisites"],
                        "hint":graph()[concept][language]["rule"]} for r in rows],
            "external_validation":False,"training_performed":False}

def review_lesson(example_id,answer):
    if type(answer) is not str or len(answer)>4096:
        raise ValueError("Invalid learner answer")
    from .logos_omega_foundation import parse
    row=next((r for r in dataset() if r["id"]==example_id),None)
    if row is None:
        raise ValueError("Unknown lesson")
    val=parse(answer,row["topic"])
    target=parse(recompute(row),row["topic"])
    return {"correct":val is not None and val==target,"worked_solution":row["chosen"],
            "expected":row["expected"],"source":row["source"],"external_validation":False}

def compare_mastery(before,after,*,mode="neural_only"):
    """Full public audit. No caller-supplied scores or external-certification flag."""
    rows=suite()["audit"]
    ids={r["id"] for r in rows}
    if type(before) is not dict or type(after) is not dict or set(before)!=ids or set(after)!=ids:
        raise ValueError("Complete paired audit required")
    if any(type(v) is not str or len(v)>4096 for m in (before,after) for v in m.values()):
        raise ValueError("Invalid raw output")
    p=paired("audit",before,after,mode=mode)
    retention=p["retention"]
    checks={"each_cell_at_least_90":p["after"]["meets_90_point_target"],
            "each_cell_lower_bound_at_least_80":p["after"]["meets_80_lower_bound"],
            "retention_at_least_95":retention is not None and retention>=.95,
            "no_domain_regression":all(p["after"]["domains"][d]["accuracy"]>=p["before"]["domains"][d]["accuracy"] for d in DOMAINS)}
    return {"mode":mode,"comparison":p,"checks":checks,
            "internal_target_passed":all(checks.values()),"external_gate_passed":False,
            "automatic_promotion":False}

def checkpoint(path,selection,plan):
    """Write-once curriculum/plan evidence; not a neural-weight checkpoint."""
    p=Path(path)
    if digest(selection["rows"])!=selection["curriculum_sha256"] or plan["curriculum_sha256"]!=selection["curriculum_sha256"]:
        raise ValueError("Checkpoint curriculum mismatch")
    body={"selection":selection,"plan":plan}
    data={"body":body,"sha256":digest(body)}
    with p.open("x",encoding="utf-8") as f:
        json.dump(data,f,sort_keys=True,ensure_ascii=False)
    return data["sha256"]

def restore_checkpoint(path,expected_sha256):
    p=Path(path)
    if p.is_symlink() or p.stat().st_size>4*1024*1024:
        raise ValueError("Invalid plan checkpoint")
    data=json.loads(p.read_text(encoding="utf-8"))
    if digest(data["body"])!=data["sha256"] or data["sha256"]!=expected_sha256:
        raise ValueError("Checkpoint integrity failure")
    return data["body"]
