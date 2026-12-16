"""V5 stage 10: replay training evidence, evaluate only with explicit consent."""
import argparse
import asyncio
import hashlib
import math
import tempfile
import zipfile
from collections import Counter,defaultdict
from pathlib import Path
from .sapiens_curriculum import digest
from .sapiens_independent import read
from .sapiens_training import MODEL,REVISION,tensor_digest
from .sapiens_v3_runner import resource_check,restore,write
from .sapiens_v3_evaluation import collect_state
from .sapiens_v4_runner import observe,restore_snapshot
from .sapiens_v4_selection import grade,STRATA
from .sapiens_v4_qualification import compare_historical
from .sapiens_v5_error_audit import SOURCE_ARCHIVE_SHA256 as V4_SHA
from .sapiens_v5_runner import SOURCE_SHA,unpack_source,batch_keys,feedback_rows,METHOD_WEIGHT
from .sapiens_v5_audit import evidence,audit
from .sapiens_v5_adaptive import AdaptiveSchedule
from .sapiens_v5_retention import anchors
from .sapiens_v5_generalization import corrective_corpus
from .sapiens_v5_selection import Selection

REFERENCE_SHA="9f68d1ec4388f701413ee90b42e61e028b0c9caeac2780f0101f4954f93badd9"

def verified_members(path,expected,names):
    if not path.is_file() or path.stat().st_size>8_000_000:raise ValueError("Invalid archive size")
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=expected:raise ValueError("Archive digest mismatch")
    import io
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if any(z.getinfo(n).file_size>8_000_000 for n in names):raise ValueError("Oversized member")
        return {n:z.read(n) for n in names}

def verify_v4(archive,previous,source_adapter,cpu=None,adapters=None,directory=None):
    import json
    members=verified_members(archive,V4_SHA,("training.json","adapter.safetensors"))
    r=json.loads(members["training.json"])
    start=previous["adapter_after_sha256"]
    if r["adapter_before_sha256"]!=start or r["adapter_after_sha256"]!=start or r["weights_changed"] is not False or r["selection"]["selected_step"]!=0 or r["base_after_sha256"]!=previous["base_after_sha256"]:
        raise ValueError("V4 state is not identical to V3 according to pinned report")
    if cpu is not None:
        path=directory/"v4-adapter.safetensors"
        path.write_bytes(members["adapter.safetensors"])
        restore_snapshot(cpu.torch,adapters,path,start)
        restore_snapshot(cpu.torch,adapters,source_adapter,start)
    return {"archive_sha256":V4_SHA,"selected_step":0,"adapter_sha256":start,
            "same_selected_state_as_v3":True}

def replay(previous,hashes,trained):
    r=read(trained/"training.json");pre=read(trained/"preflight.json")
    suites=evidence();commits={k:digest(v) for k,v in suites.items()}
    start=previous["adapter_after_sha256"];base=previous["base_after_sha256"]
    if r.get("source_archive_sha256")!=SOURCE_SHA or r.get("source_hashes")!=hashes or r.get("suite_commitments")!=commits:
        raise ValueError("Source or suite mismatch")
    if pre.get("source_hashes")!=hashes or pre.get("source_archive_sha256")!=SOURCE_SHA or pre.get("adapter_sha256")!=start or pre.get("restore_verified") is not True or pre.get("training_performed") is not False:
        raise ValueError("Preflight evidence mismatch")
    proof=pre.get("perturbation_restore",{})
    from .sapiens_independent import validate_hash
    validate_hash(proof.get("perturbed_sha256"))
    if proof.get("before_sha256")!=start or proof.get("restored_sha256")!=start or proof["perturbed_sha256"]==start:raise ValueError("Missing perturbation recovery evidence")
    loss=pre.get("forward_loss")
    if type(loss) not in (float,int) or not math.isfinite(loss) or loss<0:raise ValueError("Invalid preflight forward loss")
    if pre.get("software",{}).get("evaluation_commitments")!=commits or pre["software"].get("training_sha256")!=audit()["training_sha256"]:raise ValueError("Corpus commitment mismatch")
    if pre.get("tokenizer")!=read(trained/"tokenizer.json") or pre["tokenizer"]["positives"]!=736 or not 1<=pre["tokenizer"]["max_tokens"]<=512:raise ValueError("Invalid tokenizer evidence")
    if r.get("adapter_before_sha256")!=start or r.get("base_before_sha256")!=base or r.get("base_after_sha256")!=base or r.get("base_unchanged") is not True:
        raise ValueError("Invalid base lineage")
    steps=r.get("optimizer_steps");losses=r.get("losses")
    if type(steps) is not int or steps not in (92,138,184) or r.get("examples")!=steps*4 or r.get("planned_examples")!=736 or not isinstance(losses,list) or len(losses)!=steps or any(type(v) not in (float,int) or not math.isfinite(v) or v<0 for v in losses):
        raise ValueError("Invalid exposure evidence")
    if r.get("training_performed") is not True or r.get("method_weight")!=METHOD_WEIGHT or r.get("final_holdout_evaluated") is not False:raise ValueError("Invalid experiment configuration")
    fresh=corrective_corpus();sources={**anchors(),"corrective":fresh}
    lookup={(s,x["id"]):x for s,rows in sources.items() for x in rows}
    plan=AdaptiveSchedule(fresh)
    selector=Selection(suites["development"],commits["development"],start,{x["prompt"] for x in suites["final"]})
    selector.observe(0,start,read(trained/"development-000.json"))
    used=set();events=[];pairs=[]
    for block in range(1,steps//46+1):
        raw=read(trained/f"batches-{block}.json")
        if raw!=plan.next_block():raise ValueError("Adaptive schedule mismatch")
        batches=batch_keys(raw,set(lookup),used)
        for i,batch in enumerate(batches,(block-1)*46+1):
            selector.rate(i)
            n=sum("rejected" in lookup[k] for k in batch)
            if n:pairs.append((i,n))
            used.update(batch)
        feedback=read(trained/f"feedback-{block}.json")
        rows=feedback_rows(batches,lookup)
        step=block*46
        dev=read(trained/f"development-{step:03d}.json")
        if feedback.get("suite_sha256")!=digest(rows) or feedback.get("adapter_sha256")!=dev.get("adapter_sha256"):
            raise ValueError("Feedback identity mismatch")
        plan.observe(feedback["records"])
        decision=selector.observe(step,dev["adapter_sha256"],dev,losses[step-46:step])
        action=decision["rate_decision"]
        if action["restore_best"]:
            # Replay claimed decisions; actual tensor identity is separately verified in evaluate.
            selector.acknowledge_restore(decision["selected_adapter_sha256"],action["reset_optimizer"])
        if action["halt"]!=(step==steps):raise ValueError("Unexpected stopping point")
        event={"block":block,"step":step,"feedback_sha256":digest(feedback),"batches_sha256":digest(raw)}
        if action["restore_best"]:event["restoration"]={"adapter_sha256":decision["selected_adapter_sha256"],"optimizer_reset":action["reset_optimizer"]}
        events.append(event)
    # JSON serialization turns integer difficulty-tier keys into strings.
    import json
    canonical=lambda x:json.loads(json.dumps(x,allow_nan=False))
    if r.get("schedule")!=canonical(plan.manifest()) or r.get("selection")!=canonical(selector.manifest()) or r.get("events")!=events:
        raise ValueError("Experiment replay mismatch")
    ranks=r.get("ranking_losses")
    if not isinstance(ranks,list) or len(ranks)!=len(pairs):raise ValueError("Missing ranking evidence")
    for row,(s,n) in zip(ranks,pairs):
        if row.get("step")!=s or row.get("pairs")!=n or type(row.get("loss")) not in (int,float) or not math.isfinite(row["loss"]) or row["loss"]<0:raise ValueError("Invalid ranking evidence")
    after=selector.manifest()["selected_adapter_sha256"]
    if not selector.manifest()["selection_complete"] or r.get("adapter_after_sha256")!=after or r.get("weights_changed") is not (start!=after) or len(used)!=steps*4:raise ValueError("Invalid selected state")
    return r,suites,commits

def compare_final(rows,baseline,candidate,before,after,commitment):
    if len(rows)!=84 or digest(rows)!=commitment or any(r["split"]!="final" for r in rows):raise ValueError("Wrong final suite")
    a,sa=grade(rows,baseline,before,commitment);b,sb=grade(rows,candidate,after,commitment)
    totals=Counter();counts=Counter();groups=defaultdict(list)
    for r in rows:
        k=(r["stratum"],r["language"]);totals[k]+=1;counts[k]+=int(b[r["id"]]);groups[r["group"]].append(b[r["id"]])
    if set(totals)!={(s,l) for s in STRATA for l in ("en","fr")} or set(totals.values())!={6} or len(groups)!=42 or any(len(g)!=2 for g in groups.values()):raise ValueError("Unbalanced final suite")
    lost=sum(a[k] and not b[k] for k in a);gained=sum(not a[k] and b[k] for k in a)
    checks={"new_adapter":before!=after,"no_previous_correct_loss":lost==0,"strict_gain":gained>lost,
            "each_stratum_language_80_percent":all(5*counts[k]>=4*n for k,n in totals.items()),
            "complete_groups_80_percent":5*sb["complete_groups"]>=4*sb["groups"],"no_critical_failures":sb["critical_failures"]==0}
    return {"checks":checks,"baseline":sa,"candidate":sb,"lost":lost,"gained":gained,
      "strata":{s:{l:{"correct":counts[s,l],"total":totals[s,l]} for l in ("en","fr")} for s in STRATA}}

def evaluate(source_archive,v4_archive,trained,out,allow_download=False):
    from .sapiens_cpu import CPUModel
    resources=resource_check()
    with tempfile.TemporaryDirectory() as tmp:
        directory=Path(tmp)
        previous,hashes=unpack_source(source_archive,directory)
        r,suites,commits=replay(previous,hashes,trained)
        out.mkdir(parents=True,exist_ok=False)
        cpu=CPUModel(MODEL,REVISION,allow_download)
        adapters=restore(cpu,directory/"adapter.safetensors",previous)
        before=tensor_digest(adapters);after=r["adapter_after_sha256"]
        frozen={n:p for n,p in cpu.model.named_parameters() if not p.requires_grad}
        base=tensor_digest(frozen)
        v4=verify_v4(v4_archive,previous,directory/"adapter.safetensors",cpu,adapters,directory)
        # Verify the actual selected checkpoint, and the exported adapter.
        selected=r["selection"]["selected_step"]
        restore_snapshot(cpu.torch,adapters,trained/f"checkpoint-{selected:03d}.safetensors",after)
        restore_snapshot(cpu.torch,adapters,trained/"adapter.safetensors",after)
        restore_snapshot(cpu.torch,adapters,directory/"adapter.safetensors",before)
        write(out/"baseline-final.json",asyncio.run(observe(cpu,adapters,suites["final"])))
        if after==before:
            if tensor_digest(frozen)!=base or tensor_digest(adapters)!=before:raise RuntimeError("Evaluation altered weights")
            write(out/"integrity.json",{"base_sha256":base,"before":before,"after":after,"v4":v4,"distinct_candidate":False})
            return
        restore_snapshot(cpu.torch,adapters,trained/"adapter.safetensors",after)
        write(out/"candidate-final.json",asyncio.run(observe(cpu,adapters,suites["final"])))
        write(out/"candidate-historical.json",asyncio.run(collect_state(cpu,adapters)))
        if tensor_digest(frozen)!=base or tensor_digest(adapters)!=after:raise RuntimeError("Evaluation altered weights")
        write(out/"integrity.json",{"base_sha256":base,"before":before,"after":after,"v4":v4,"distinct_candidate":True})

def qualify(source_archive,v4_archive,reference_archive,trained,evaluated,output):
    import json
    with tempfile.TemporaryDirectory() as tmp:
        directory=Path(tmp);previous,hashes=unpack_source(source_archive,directory)
        r,suites,commits=replay(previous,hashes,trained)
        before=previous["adapter_after_sha256"];after=r["adapter_after_sha256"]
        v4=verify_v4(v4_archive,previous,directory/"adapter.safetensors")
        expected={"base_sha256":previous["base_after_sha256"],"before":before,"after":after,"v4":v4,"distinct_candidate":before!=after}
        if read(evaluated/"integrity.json")!=expected:raise ValueError("Evaluation lineage mismatch")
        baseline=read(evaluated/"baseline-final.json")
        grade(suites["final"],baseline,before,commits["final"])
        if before==after:
            result={"synthetic_pilot_passed":False,"reason":"baseline_retained_no_distinct_candidate","v4":v4}
        else:
            final=compare_final(suites["final"],baseline,read(evaluated/"candidate-final.json"),before,after,commits["final"])
            ref=json.loads(verified_members(reference_archive,REFERENCE_SHA,("observations.json",))["observations.json"])
            historical=compare_historical(ref,read(evaluated/"candidate-historical.json"),before,after)
            result={"final":final,"historical":historical,"v4":v4,"synthetic_pilot_passed":all(final["checks"].values()) and all(historical["checks"].values())}
        result.update({"suite_commitments":commits,"adapter_sha256":after,"independent_validation":False,
            "inference_authenticated":False,"educational_effectiveness_verified":False,"automatic_promotion":False,"release_ready":False})
        write(output,result)
        return 0 if result["synthetic_pilot_passed"] else 1

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stage",choices=("evaluate","qualify"),required=True)
    for name in ("source-archive","v4-archive","trained","output"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--reference-archive",type=Path);p.add_argument("--evaluated",type=Path)
    p.add_argument("--confirm");p.add_argument("--allow-download",action="store_true")
    a=p.parse_args()
    if a.stage=="evaluate":
        if a.confirm!="EVAL-V5":p.error("Explicit evaluation permission required")
        evaluate(a.source_archive,a.v4_archive,a.trained,a.output,a.allow_download);return 0
    if not a.reference_archive or not a.evaluated:p.error("Existing evaluation archives required")
    return qualify(a.source_archive,a.v4_archive,a.reference_archive,a.trained,a.evaluated,a.output)
if __name__=="__main__":raise SystemExit(main())
