"""V4: continue the verified V3 adapter with replay and new worked problems."""
import argparse
import asyncio
import hashlib
import json
import time
from pathlib import Path
from .logos_teacher import pack_curriculum,verified_examples
from .logos_reasoning_pilot import curriculum,probe,metrics
from .logos_retention import restore,retention
from .sapiens_training import MODEL,REVISION,train,encode,tensor_digest

BASE_SHA="76542aea9ec22adddae3ec4b86fcb5450bf0879e2c2dbbe398d4f511bd635daf"
V3_SHA="bf67caa68f552cfc80753efbbb2eba38f323f4cc646ed99d2a56c99e6560d669"
EPOCHS=2
LR=0.0002
TOKEN_BUDGET=40960

def worked(row):
    a,b=row["n"]+2,row["n"]%7+2
    if row["topic"]=="fraction_addition":
        work=f"1/{a} + 1/{a+1} = ({a+1} + {a})/({a} * {a+1}) = {2*a+1}/{a*(a+1)} = {row['expected']}."
    elif row["topic"]=="kinetic_energy":
        work=f"E = {a} * {b}^2 / 2 = {a*b*b}/2 J = {row['expected']}."
    else:
        raise ValueError("Unexpected expansion topic")
    fr=row["language"]=="fr"
    suffix=" Montre le calcul puis écris Réponse : valeur." if fr else " Show the calculation then write Answer: value."
    return {**row,"prompt":row["prompt"]+suffix,
            "chosen":work+"\n"+("Réponse : " if fr else "Answer: ")+row["expected"]}

def curriculum_v4():
    old=curriculum()
    replay=[r for t in ("linear_equation","mean") for l in ("fr","en")
            for r in [x for x in old["train"] if x["topic"]==t and x["language"]==l][::2]]
    packets=pack_curriculum()
    result={"replay":replay}
    for s in ("train","validation","transfer"):
        rows=verified_examples(packets[s],s)
        selected=[r for r in rows if r["topic"] in ("fraction_addition","kinetic_energy")]
        result[s]=[worked(r) for t in ("fraction_addition","kinetic_energy") for l in ("fr","en")
                   for r in [x for x in selected if x["topic"]==t and x["language"]==l][::2 if s=="train" else 3]]
    assert [len(result[s]) for s in ("replay","train","validation","transfer")]==[48,48,8,8]
    ids=[r["id"] for rows in result.values() for r in rows]
    if len(ids)!=len(set(ids)):
        raise ValueError("Duplicate examples")
    return result

def load_previous(root):
    p=Path(root)/"report.json"
    with p.open("rb") as f:
        raw=f.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:
        raise ValueError("Oversized V3 report")
    report=json.loads(raw)
    if (report["model"],report["revision"])!=(MODEL,REVISION):
        raise ValueError("V3 report model mismatch")
    if report["training"]["adapter_after_sha256"]!=V3_SHA or report["training"]["base_after_sha256"]!=BASE_SHA:
        raise ValueError("Unexpected V3 report identity")
    return report

def run(output,previous,allow_download=False):
    from .sapiens_cpu import CPUModel
    from safetensors.torch import save_file,load_file
    started=time.monotonic()
    root=Path(output)
    root.mkdir(parents=True,exist_ok=False)
    prior=load_previous(previous)
    student=CPUModel(MODEL,REVISION,allow_download,device="cpu")
    restore(student,Path(previous)/"experimental_adapter.safetensors",adapter_sha256=V3_SHA,base_sha256=BASE_SHA)
    old=curriculum()
    new=curriculum_v4()
    old_before={s:asyncio.run(probe(student,old[s])) for s in ("development","transfer")}
    # Exact outputs from the restored model must agree with the archived V3 report.
    for s in old_before:
        if [(r["id"],r["raw"]) for r in old_before[s]]!=[(r["id"],r["raw"]) for r in prior[s]["after"]]:
            raise RuntimeError("V3 restored inference differs; refusing continuation")
    new_before={s:asyncio.run(probe(student,new[s])) for s in ("validation","transfer")}
    rows=new["replay"]+new["train"]
    encoded=[encode(student.tokenizer,r) for r in rows]
    tokens=sum(len(x) for x,_ in encoded)*EPOCHS
    if tokens>TOKEN_BUDGET:
        raise ValueError("Token budget exceeded")
    adapters,stats=train(student,rows,epochs=EPOCHS,lr=LR,
                         resume={"adapter_sha256":V3_SHA,"base_sha256":BASE_SHA})
    path=root/"experimental_adapter.safetensors"
    save_file({n:p.detach().cpu().contiguous() for n,p in adapters.items()},str(path),
              metadata={"model":MODEL,"revision":REVISION,"status":"experimental"})
    if tensor_digest(load_file(str(path)))!=stats["adapter_after_sha256"]:
        raise RuntimeError("Adapter digest mismatch")
    manifest={"replay_examples":48,"new_examples":48,"input_tokens_all_epochs":tokens,
              "token_budget":TOKEN_BUDGET,"parent_adapter_sha256":V3_SHA,
              "curriculum_sha256":hashlib.sha256(json.dumps(new,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
              "held_out_used":False,"optimizer_state_restored":False}
    (root/"training.json").write_text(json.dumps({"manifest":manifest,"training":stats},indent=2),encoding="utf-8")
    old_after={s:asyncio.run(probe(student,old[s])) for s in ("development","transfer")}
    new_after={s:asyncio.run(probe(student,new[s])) for s in ("validation","transfer")}
    candidate={s:{"after":old_after[s]} for s in old_after}
    report={"model":MODEL,"revision":REVISION,"manifest":manifest,"training":stats,
            "restored_v3_outputs_identical":True,
            "retention":retention(prior,candidate),
            "old_skills":{s:{"before":old_before[s],"after":old_after[s],"comparison":metrics(old_before[s],old_after[s])} for s in old_before},
            "new_skills":{s:{"before":new_before[s],"after":new_after[s],"comparison":metrics(new_before[s],new_after[s])} for s in new_before},
            "seconds":time.monotonic()-started,"automatic_promotion":False,
            "scope":"V3 replay plus two familiar synthetic topics; repeated diagnostic, not independent broad validation"}
    (root/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--previous",required=True,type=Path)
    p.add_argument("--allow-download",action="store_true")
    p.add_argument("--confirm-training",action="store_true")
    a=p.parse_args()
    if not a.confirm_training:
        p.error("Explicit training permission required")
    run(a.output,a.previous,a.allow_download)
