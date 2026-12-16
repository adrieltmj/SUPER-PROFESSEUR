"""V6-R1: isolated, matched format bridge; diagnostic only until separately approved."""
from collections import Counter
from copy import deepcopy
from .sapiens_curriculum import digest
from .sapiens_training import encode
from .sapiens_v4_cache import canonical
from .sapiens_v4_balanced import normalize
from .sapiens_v5_audit import evidence
from .sapiens_v6_curriculum import sources
from .sapiens_v6_diagnostic_review import bridge,grade_method
from .sapiens_v6_experiment import experiment
from .sapiens_v6_objective import plan
from .sapiens_v6_repetition import generate as contrasts,wrong_completion,FALLBACK
from .sapiens_v6_retention import probes

VERSION="v6-r1"
LEGACY_SHA="2437a135ddd877a1b115c042cbeefda5dcf8eeb5b4595230f43a95ae2e64515d"
BRIDGE_PER_LANGUAGE=4

@canonical
def materials():
    legacy=experiment()
    if digest(legacy)!=LEGACY_SHA:raise ValueError("Historical protocol changed")
    p=deepcopy(legacy)
    lookup={(s,r["id"]):r for s,rows in sources().items() for r in rows}
    pairs={r["id"]:r for r in contrasts()}
    original=[lookup[x["source"],x["id"]] for e in p["entries"] for x in e["batch"]]
    occupied={normalize(r["question"]) for r in original}
    held={normalize(r["question"]) for rows in evidence().values() for r in rows}
    selected=[];replacements=[];coverage=Counter();family=Counter()
    candidates=bridge()["rows"]
    for e in p["entries"]:
        for i,x in enumerate(e["batch"]):
            row=lookup[x["source"],x["id"]]
            lang=row["language"]
            if x["source"]!="corrective" or row["kind"]!="method" or coverage[lang]>=BRIDGE_PER_LANGUAGE:continue
            eligible=[r for r in candidates if r["language"]==lang and normalize(r["question"]) not in occupied|held]
            if not eligible:raise ValueError("Insufficient disjoint bridge")
            new=min(eligible,key=lambda r:(family[lang,r["family"]],r["id"]))
            if not grade_method(new,new["chosen"])["correct"]:raise ValueError("Invalid bridge target")
            negative=new.get("rejected")
            if not negative:
                negative=next((v for expr in FALLBACK if (v:=wrong_completion(new,expr)) is not None),None)
            if negative is None or not negative.startswith("EXPR: ") or wrong_completion(new,negative.splitlines()[0][6:])!=negative:
                raise ValueError("Bridge lacks verified negative")
            pair={**new,"rejected":negative,"method_id":new["id"]}
            pair["id"]=digest({k:v for k,v in pair.items() if k!="id"})
            pairs[pair["id"]]=pair
            lookup["corrective",new["id"]]=new
            e["batch"][i]={"source":"corrective","id":new["id"]}
            e["pairs"]=sorted([q for q in e["pairs"] if q["index"]!=i]+[{"index":i,"pair_id":pair["id"]}],key=lambda q:q["index"])
            replacements.append({"step":e["step"],"index":i,"removed_id":row["id"],"added_id":new["id"],"language":lang})
            selected.append(new);occupied.add(normalize(new["question"]));coverage[lang]+=1;family[lang,new["family"]]+=1
            break
        if coverage=={"en":BRIDGE_PER_LANGUAGE,"fr":BRIDGE_PER_LANGUAGE}:break
    if coverage!={"en":BRIDGE_PER_LANGUAGE,"fr":BRIDGE_PER_LANGUAGE}:raise ValueError("Bridge coverage incomplete")
    used={};used_pairs={}
    for e,old in zip(p["entries"],legacy["entries"]):
        plan(e["batch"],"supervised")
        if [x for x in e["batch"] if x["source"]!="corrective"]!=[x for x in old["batch"] if x["source"]!="corrective"]:
            raise ValueError("Rehearsal changed")
        if Counter(lookup[x["source"],x["id"]]["language"] for x in e["batch"] if x["source"]=="corrective")!={"en":1,"fr":1}:raise ValueError("Language imbalance")
        for x in e["batch"]:
            key=(x["source"],x["id"])
            if key in used:raise ValueError("Duplicate exposure")
            used[key]=lookup[key]
        for q in e["pairs"]:
            pair=pairs[q["pair_id"]];x=e["batch"][q["index"]];row=lookup[x["source"],x["id"]]
            if pair["method_id"]!=row["id"] or pair["prompt"]!=row["prompt"] or pair["chosen"]!=row["chosen"]:raise ValueError("Contrast mismatch")
            used_pairs[pair["id"]]=pair
    if len(used)!=96 or len({normalize(r["prompt"]) for r in used.values()})!=96:raise ValueError("Invalid exposure size")
    p.update({"version":VERSION,"parent_experiment_sha256":LEGACY_SHA,"bridge_replacements":replacements,
              "bridge_sha256":digest(selected),"active_positive_sha256":digest(list(used.values())),
              "active_negative_sha256":digest(list(used_pairs.values())),
              "corpus_sha256":digest(list(used.values())),"contrast_sha256":digest(list(used_pairs.values())),
              "schedule_policy":"matched_frozen_with_bilingual_format_bridge",
              "execution_authorized":False})
    # Use JSON-compatible lists, not tuple-keyed mappings in commitments.
    return {"plan":p,"positive":[{"source":s,"row":r} for (s,_),r in used.items()],
            "negative":list(used_pairs.values())}

def reinforced_plan():return materials()["plan"]

def prepare_reinforced(tokenizer):
    m=materials();p=m["plan"]
    lookup={(x["source"],x["row"]["id"]):x["row"] for x in m["positive"]}
    pairs={x["id"]:x for x in m["negative"]}
    entries=[];pos_lengths=[];neg_lengths=[];eval_lengths=[]
    for e in p["entries"]:
        pos=[encode(tokenizer,lookup[x["source"],x["id"]]) for x in e["batch"]]
        neg=[encode(tokenizer,{**pairs[x["pair_id"]],"chosen":pairs[x["pair_id"]]["rejected"]}) for x in e["pairs"]]
        entries.append((pos,neg))
        for encoded,lengths in ((pos,pos_lengths),(neg,neg_lengths)):
            for ids,labels in encoded:
                if len(ids)!=len(labels) or labels[-1]!=tokenizer.eos_token_id or not any(x!=-100 for x in labels):
                    raise ValueError("Invalid encoding")
                lengths.append(len(ids))
    for r in evidence()["development"]+probes():
        prefix=tokenizer.apply_chat_template([{"role":"user","content":r["prompt"]}],tokenize=True,add_generation_prompt=True)
        if not prefix or len(prefix)+p["max_generation_tokens"]>p["max_length"]:raise ValueError("Evaluation context bound")
        eval_lengths.append(len(prefix))
    return {"experiment_sha256":digest(p),"positives":len(pos_lengths),"negatives":len(neg_lengths),
            "max_positive_tokens":max(pos_lengths),"max_negative_tokens":max(neg_lengths),
            "max_evaluation_prefix_tokens":max(eval_lengths),"evaluation_checks":len(eval_lengths),
            "training_performed":False,"execution_authorized":False},entries
