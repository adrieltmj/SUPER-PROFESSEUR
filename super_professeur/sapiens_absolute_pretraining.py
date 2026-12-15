"""Prepare bounded continual causal-language-model adaptation from reviewed text.
No automatic acquisition, GPU allocation, training or model promotion."""
import argparse
from collections import Counter
from decimal import Decimal, InvalidOperation
import json
import tempfile
import hashlib
from pathlib import Path
import re
from .science import digest
from .sapiens_unified import normalized
from .sapiens_multitask_gpu import configuration,load_tokenizer,read_json

VERSION="absolute-cpt-v1"
RIGHTS=("project_owned","public_domain","CC0-1.0","CC-BY-4.0")
SPLITS=("train","validation")
ROLES=("new","replay")
FIELDS={"id","work_id","language","role","split","text","text_sha256","source","rights","rights_reference","scientific_reference","reviewer","review_status","contains_private_data"}
def short(value,limit):
    return isinstance(value,str) and 1<=len(value.strip())<=limit and not any(ord(c)<32 for c in value)

def validate(documents):
    if not isinstance(documents,list) or not 4<=len(documents)<=128:raise ValueError("Expected 4–128 explicitly reviewed documents")
    ids=set();works={};texts=set();paragraphs={};counts=Counter();total=0
    for d in documents:
        if not isinstance(d,dict) or set(d)!=FIELDS:raise ValueError("Unexpected document schema")
        for k in ("id","work_id"):
            if not short(d[k],100) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}",d[k]):raise ValueError("Invalid document identity")
        if d["id"] in ids:raise ValueError("Duplicate document ID")
        ids.add(d["id"])
        if d["language"] not in ("fr","en") or d["role"] not in ROLES or d["split"] not in SPLITS:raise ValueError("Invalid language, role or split")
        if d["rights"] not in RIGHTS or d["review_status"]!="approved" or d["contains_private_data"] is not False:raise ValueError("Rights, scientific review and privacy declarations required")
        for k in ("source","rights_reference","scientific_reference","reviewer"):
            if not short(d[k],500):raise ValueError("Missing provenance reference")
        t=d["text"]
        if not isinstance(t,str) or not 200<=len(t.strip())<=16000 or len(t.encode("utf-8"))>64000 or any(ord(c)<32 and c not in "\n\t\r" for c in t):raise ValueError("Text outside bounds")
        if digest(t)!=d["text_sha256"]:raise ValueError("Text digest mismatch")
        key=normalized(t)
        if key in texts:raise ValueError("Duplicate normalized document")
        texts.add(key)
        if works.setdefault(d["work_id"],d["split"])!=d["split"]:raise ValueError("Source work crosses evaluation boundary")
        for para in re.split(r"\n\s*\n",t):
            p=normalized(para)
            if len(p)>=80 and paragraphs.setdefault(p,d["split"])!=d["split"]:raise ValueError("Shared normalized paragraph crosses evaluation boundary")
        counts[(d["split"],d["role"])]+=1;total+=len(t.encode("utf-8"))
        if total>2*1024**2:raise ValueError("Corpus byte budget exceeded")
    if any(counts[(s,r)]<1 for s in SPLITS for r in ROLES):raise ValueError("New and retention text required in both splits")
    return {"schema":VERSION,"corpus_sha256":digest(documents),"documents":len(documents),"bytes":total,
            "groups":[{"split":s,"role":r,"documents":counts[(s,r)]} for s in SPLITS for r in ROLES],
            "provenance_declarations_checked":True,"rights_independently_verified":False,
            "scientific_review_independently_verified":False,"semantic_contamination_excluded":False,
            "privacy_declaration_verified_independently":False,"training_authorized":False}

def prepare(documents,tokenizer,*,block_size=512,max_train_tokens=250000):
    manifest=validate(documents)
    if type(block_size) is not int or block_size not in (128,256,512,1024) or type(max_train_tokens) is not int or not 1024<=max_train_tokens<=1000000:raise ValueError("Invalid token budget")
    eos=tokenizer.eos_token_id
    if type(eos) is not int or eos<0:raise ValueError("EOS required")
    blocks={s:[] for s in SPLITS};targets=Counter();token_sequences=set()
    for d in documents:
        raw=list(tokenizer.encode(d["text"],add_special_tokens=False))
        if len(raw)<2 or any(type(x) is not int or x<0 for x in raw) or eos in raw:raise ValueError("Invalid raw text tokenization or embedded EOS")
        tokens=raw+[eos]
        # Adjacent blocks share exactly one context token. Every next-token
        # transition is scored once; no cross-document attention or truncation.
        count=0;start=0
        while start<len(tokens)-1:
            chunk=tokens[start:start+block_size]
            signature=tuple(chunk)
            if signature in token_sequences:raise ValueError("Duplicate token block")
            token_sequences.add(signature)
            row={"split":d["split"],"document_id":d["id"],"role":d["role"],"offset":start,"input_ids":chunk}
            row["id"]=digest(row);blocks[d["split"]].append(row)
            count+=len(chunk)-1;start+=len(chunk)-1
        if count!=len(raw):raise RuntimeError("Lost causal transition")
        targets[(d["split"],d["role"])]+=count
        if sum(targets[("train",r)] for r in ROLES)>max_train_tokens or sum(targets[("validation",r)] for r in ROLES)>250000:raise ValueError("Token budget exceeded; no truncation")
    n=targets[("train","new")];r=targets[("train","replay")]
    if not n or not r or 5*r<n+r or 2*r>n+r:raise ValueError("Retention text must contribute 20–50% of training targets")
    result={"schema":VERSION,"corpus":manifest,"block_size":block_size,"max_train_tokens":max_train_tokens,
            "groups":[{"split":s,"role":r,"target_tokens":targets[(s,r)],"blocks":sum(b["role"]==r for b in blocks[s])} for s in SPLITS for r in ROLES],
            "blocks_sha256":digest(blocks),"cross_document_packing":False,"truncated_tokens":0,
            "objective":"causal_next_token_prediction_not_supervised_qa","validation_used_for_gradient":False,
            "training_authorized":False,"training_performed":False}
    return blocks,result|{"report_sha256":digest(result)}

def compare(blocks,before,after):
    """Paired held-out token NLL sums, not a substitute for reasoning benchmarks."""
    if not isinstance(blocks,list) or not blocks or len(blocks)>250000:raise ValueError("Validation blocks required")
    if any(not isinstance(b,dict) or set(b)!={"id","split","document_id","role","offset","input_ids"} or b["split"]!="validation" or b["role"] not in ROLES or not isinstance(b["input_ids"],list) or not 2<=len(b["input_ids"])<=1024 or digest({k:v for k,v in b.items() if k!="id"})!=b["id"] for b in blocks):raise ValueError("Canonical validation block required")
    expected={b["id"]:b for b in blocks}
    if len(expected)!=len(blocks):raise ValueError("Duplicate blocks")
    def checked(values):
        if not isinstance(values,dict) or set(values)!=set(expected):raise ValueError("Complete paired NLL required")
        result={}
        for ident,v in values.items():
            if not isinstance(v,dict) or set(v)!={"target_tokens","nll_sum"} or type(v["target_tokens"]) is not int or v["target_tokens"]!=len(expected[ident]["input_ids"])-1 or v["target_tokens"]<1:raise ValueError("Token count mismatch")
            if not isinstance(v["nll_sum"],str) or len(v["nll_sum"])>64 or not re.fullmatch(r"\d{1,12}(?:\.\d{1,18})?",v["nll_sum"]):raise ValueError("Bounded decimal NLL string required")
            try:x=Decimal(v["nll_sum"])
            except InvalidOperation as exc:raise ValueError("Invalid NLL") from exc
            if not x.is_finite() or x<0 or x>1000*v["target_tokens"]:raise ValueError("Invalid NLL")
            result[ident]=x
        return result
    b=checked(before);a=checked(after);groups={}
    for role in ROLES:
        ids=[k for k,v in expected.items() if v["role"]==role]
        if not ids:raise ValueError("Both held-out roles required")
        n=sum(before[k]["target_tokens"] for k in ids)
        left=sum(b[k] for k in ids);right=sum(a[k] for k in ids)
        passed=right<left if role=="new" else right<=left*Decimal("1.05")
        groups[role]={"target_tokens":n,"before_mean_nll":str(left/n),"after_mean_nll":str(right/n),"passed":passed}
    # Avoid hiding severe local regression behind aggregate retention.
    replay_docs={}
    for k,v in expected.items():
        if v["role"]=="replay":
            d=replay_docs.setdefault(v["document_id"],[Decimal(0),Decimal(0)])
            d[0]+=b[k];d[1]+=a[k]
    doc_gate=all(y<=x*Decimal("1.10") for x,y in replay_docs.values())
    result={"groups":groups,"replay_document_gate":doc_gate,"text_retention_gate_passed":doc_gate and all(v["passed"] for v in groups.values()),
            "validation_blocks_sha256":digest(blocks),"before_sha256":digest(before),"after_sha256":digest(after),
            "metrics_independently_verified":False,"reasoning_retention_required":True,"automatic_promotion":False}
    return result|{"report_sha256":digest(result)}

def export_blocks(destination,blocks,report):
    dest=Path(destination)
    if dest.exists():raise FileExistsError(dest)
    if set(blocks)!=set(SPLITS) or digest(blocks)!=report["blocks_sha256"]:raise ValueError("Block manifest mismatch")
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix=".cpt-") as temp:
        stage=Path(temp)/"data";stage.mkdir()
        hashes={}
        for split in SPLITS:
            if any(row["split"]!=split for row in blocks[split]):raise ValueError("Split mismatch")
            raw="".join(json.dumps(row,ensure_ascii=False,separators=(",",":"))+"\n" for row in blocks[split]).encode("utf-8")
            (stage/(split+".jsonl")).write_bytes(raw)
            hashes[split+".jsonl"]=hashlib.sha256(raw).hexdigest()
        (stage/"manifest.json").write_text(json.dumps({"preparation":report,"files_sha256":hashes,"training_authorized":False},indent=2),encoding="utf-8")
        stage.rename(dest)
    return hashes

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("documents",type=Path);p.add_argument("--tokenizer",action="store_true");p.add_argument("--allow-download",action="store_true")
    p.add_argument("--export",type=Path);p.add_argument("--output",type=Path);p.add_argument("--block-size",type=int,default=512);p.add_argument("--max-train-tokens",type=int,default=250000)
    a=p.parse_args()
    if a.export and not a.tokenizer:p.error("Token export requires tokenizer audit")
    if a.allow_download and not a.tokenizer:p.error("Explicit tokenizer audit required")
    docs=read_json(a.documents,3*1024**2)
    if a.tokenizer:
        cfg=configuration("lora",1,4);tok,_=load_tokenizer(cfg,a.allow_download)
        blocks,result=prepare(docs,tok,block_size=a.block_size,max_train_tokens=a.max_train_tokens)
        result={"configuration":cfg,"preparation":result}
        if a.export:result["files_sha256"]=export_blocks(a.export,blocks,result["preparation"])
    else:result=validate(docs)
    if a.output:
        with a.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=="__main__":main()
