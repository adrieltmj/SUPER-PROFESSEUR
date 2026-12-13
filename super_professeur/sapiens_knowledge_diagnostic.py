"""Diagnose position bias without repeating failed training or promoting weights."""
import argparse
import json
import math
from pathlib import Path
from .knowledge import SEEDS, terms
from .sapiens_knowledge_pilot import build_data, first_sentence
from .sapiens_training import MODEL, REVISION, RANK, ALPHA, attach, tensor_digest

ADAPTER_SHA="f47105d59a1fb58961446fc8bd28db6a22cbdb9ac3117a370cd46934333ddbe3"
BASE_SHA="76542aea9ec22adddae3ec4b86fcb5450bf0879e2c2dbbe398d4f511bd635daf"
MARGIN=0.05

def choice(delta,margin=MARGIN):
    if not math.isfinite(delta) or abs(delta)<=margin:
        return None
    return "A" if delta>0 else "B"

def paired_choice(forward,reverse,margin=MARGIN):
    # Compare the same physical excerpt in both positions. Abstain if tied.
    result=choice((forward-reverse)/2,margin)
    return (result,{"A":"B","B":"A"}.get(result))

def lexical_margin(row,docs):
    title=terms(docs[row["concept"]].title)
    a,b=(terms(first_sentence(docs[ident])) for ident in row["document_ids"])
    def overlap(body):
        return len(title & body)/max(1,len(title))
    return overlap(a)-overlap(b)

def label_margin(cpu,row):
    tok=cpu.tokenizer
    labels=[tok.encode(letter,add_special_tokens=False) for letter in ("A","B")]
    if any(len(x)!=1 for x in labels) or labels[0]==labels[1]:
        raise ValueError("Expected distinct single-token labels")
    prefix=tok.apply_chat_template([{"role":"user","content":row["prompt"]}],tokenize=True,add_generation_prompt=True)
    if not 1<=len(prefix)<=512:
        raise ValueError("Diagnostic token budget exceeded")
    with cpu.torch.inference_mode():
        logits=cpu.model(input_ids=cpu.torch.tensor([prefix]),use_cache=False).logits[0,-1]
        result=float(logits[labels[0][0]]-logits[labels[1][0]])
    if not math.isfinite(result):raise RuntimeError("Nonfinite label margin")
    return result

def summarize(rows,scorer,margin=MARGIN):
    records=[]
    for a,b in zip(rows[::2],rows[1::2]):
        if a["concept"]!=b["concept"] or a["document_ids"]!=b["document_ids"][::-1] or (a["chosen"],b["chosen"])!=("A","B"):
            raise ValueError("Invalid mirrored pair")
        f,r=scorer(a),scorer(b)
        raw=(choice(f,margin),choice(r,margin))
        sym=paired_choice(f,r,margin)
        records.append({"concept":a["concept"],"ids":[a["id"],b["id"]],"margins":[f,r],
                        "raw":raw,"symmetrized":sym,"raw_both_correct":raw==("A","B"),
                        "same_letter":raw[0] is not None and raw[0]==raw[1],
                        "symmetrized_correct":sym==("A","B"),"symmetrized_abstains":sym==(None,None)})
    if len(records)*2!=len(rows):raise ValueError("Odd evaluation set")
    return {"pairs":len(records),"raw_both_correct":sum(x["raw_both_correct"] for x in records),
            "raw_same_letter":sum(x["same_letter"] for x in records),
            "symmetrized_correct":sum(x["symmetrized_correct"] for x in records),
            "symmetrized_abstains":sum(x["symmetrized_abstains"] for x in records),
            "records":records}

def restore(cpu,path,manifest):
    from safetensors import safe_open
    report=json.loads((path/"report.json").read_text(encoding="utf-8"))
    if report["model"]!=MODEL or report["revision"]!=REVISION or report["manifest"]!=manifest or report["production_eligible"]:
        raise ValueError("Wrong historical experiment")
    if report["training"]["adapter_after_sha256"]!=ADAPTER_SHA or report["training"]["base_after_sha256"]!=BASE_SHA:
        raise ValueError("Unexpected historical digest")
    adapters=attach(cpu.model,cpu.torch)
    frozen={n:p for n,p in cpu.model.named_parameters() if not p.requires_grad}
    with safe_open(str(path/"unqualified_knowledge_adapter.safetensors"),framework="pt",device="cpu") as f:
        if f.metadata()!={"model":MODEL,"revision":REVISION,"rank":str(RANK),"alpha":str(ALPHA)} or set(f.keys())!=set(adapters):
            raise ValueError("Invalid historical adapter schema")
        with cpu.torch.no_grad():
            for name,p in adapters.items():
                t=f.get_tensor(name)
                if t.shape!=p.shape or t.dtype!=p.dtype or not cpu.torch.isfinite(t).all():raise ValueError("Invalid adapter tensor")
                p.copy_(t)
    if tensor_digest(adapters)!=ADAPTER_SHA or tensor_digest(frozen)!=BASE_SHA:
        raise ValueError("Historical weight digest mismatch")
    cpu.model.eval()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--allow-download",action="store_true")
    args=p.parse_args()
    if not args.allow_download:p.error("Explicit download required")
    from .sapiens_cpu import CPUModel
    _,sets,manifest=build_data()
    sets={k:v for k,v in sets.items() if k.endswith("_selection")}
    docs={d.id:d for d in SEEDS}
    cpu=CPUModel(MODEL,REVISION,True)
    results={"lexical":{k:summarize(v,lambda row:lexical_margin(row,docs),margin=0) for k,v in sets.items()},
             "base":{k:summarize(v,lambda row:label_margin(cpu,row)) for k,v in sets.items()}}
    restore(cpu,args.historical,manifest)
    results["adapter"]={k:summarize(v,lambda row:label_margin(cpu,row)) for k,v in sets.items()}
    report={"results":results,"model":MODEL,"revision":REVISION,"adapter_sha256":ADAPTER_SHA,
            "margin":MARGIN,"scope":"previously exposed development diagnostics; symmetry enforced by construction",
            "training_performed":False,"scientific_correctness_validated":False,"external_quality_gate_passed":False,"automatic_promotion":False}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({kind:{k:{n:v for n,v in result.items() if n!="records"} for k,result in groups.items()} for kind,groups in results.items()},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
