"""Build the LOGOS 14B V2 synthetic corpus from the five versioned generators.
No network or GPU, no training. Requires local Qwen3 tokenizer for preflight.
Held-out forms are isolated per generator, not an external scientific benchmark.
"""
import argparse
import collections
import hashlib
import importlib
import json
from pathlib import Path
import random
import unicodedata

MODULES=("algebra","newton","cosmos","genesis","athena")
SPLITS=("train","validation","holdout")
COUNTS={"train":2400,"validation":600,"holdout":460}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def canonical(text):
    return " ".join(unicodedata.normalize("NFKC",text).casefold().split())

def load_rows():
    out={k:[] for k in SPLITS}; seen=set(); problems=set(); counts={}
    for domain in MODULES:
        mod=importlib.import_module("logos14b_"+domain+"_v2")
        rows=mod.generate()
        forms={k:set() for k in SPLITS}
        counts[domain]=collections.Counter()
        for r in rows:
            split=r["split"]; prompt=r["prompt"]; answer=r["answer"]
            if split not in out or not isinstance(prompt,str) or not prompt.strip() or not isinstance(answer,str) or not answer.strip():
                raise ValueError("invalid row")
            key=sha(canonical(prompt).encode())
            problem=sha(canonical(r.get("problem",prompt)).encode())
            if key in seen or problem in problems: raise ValueError("duplicate normalized text")
            seen.add(key); problems.add(problem)
            forms[split].add(r["family"]); counts[domain][split]+=1
            out[split].append({"id":key,"source":domain,"family":r["family"],"split":split,
                "messages":[{"role":"user","content":prompt},{"role":"assistant","content":answer}],
                "metadata":{k:v for k,v in r.items() if k not in ("prompt","answer","split","id","family")}})
        if forms["holdout"]&(forms["train"]|forms["validation"]):
            raise ValueError("held-out family leaked within source")
    for i,split in enumerate(SPLITS):
        if len(out[split])!=COUNTS[split]: raise ValueError("unexpected count")
        random.Random(1408+i).shuffle(out[split])
    return out,counts

def preflight(rows,tokenizer):
    if tokenizer.eos_token_id is None: raise ValueError("EOS missing")
    lengths={k:[] for k in SPLITS}; seen=set()
    for split in SPLITS:
        for r in rows[split]:
            user,assistant=r["messages"]
            prefix=tokenizer.apply_chat_template([user],tokenize=True,add_generation_prompt=True,enable_thinking=False)
            answer=tokenizer.encode(assistant["content"],add_special_tokens=False)
            if not prefix or not answer or tokenizer.decode(answer,skip_special_tokens=False)!=assistant["content"]:
                raise ValueError("tokenizer roundtrip failed")
            pkey=sha(json.dumps(prefix,separators=(",",":")).encode())
            if pkey in seen: raise ValueError("duplicate tokenized prompt")
            seen.add(pkey)
            ids=prefix+answer+[tokenizer.eos_token_id]
            labels=[-100]*len(prefix)+answer+[tokenizer.eos_token_id]
            if len(ids)>512 or len(ids)!=len(labels) or any(v!=-100 for v in labels[:len(prefix)]):
                raise ValueError("sequence budget or loss masking failed")
            lengths[split].append(len(ids))
    return {k:{"count":len(v),"min":min(v),"max":max(v),"total_tokens":sum(v)} for k,v in lengths.items()}

def build(out,base):
    from transformers import AutoTokenizer
    rows,counts=load_rows()
    tok=AutoTokenizer.from_pretrained(base,local_files_only=True,trust_remote_code=False)
    stats=preflight(rows,tok)
    out.mkdir(parents=True,exist_ok=False)
    manifest={"schema":"logos14b-v2-sft-1","scope":"synthetic; not independent qualification",
              "sources":{k:dict(v) for k,v in counts.items()},"splits":{}}
    for split,group in rows.items():
        data="".join(json.dumps(r,ensure_ascii=False,sort_keys=True)+"\n" for r in group).encode()
        (out/(split+".jsonl")).write_bytes(data)
        manifest["splits"][split]={"sha256":sha(data),**stats[split]}
    (out/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2),encoding="utf-8")
    print(json.dumps(manifest,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("out",type=Path); p.add_argument("--base",required=True,type=Path)
    a=p.parse_args(); build(a.out,a.base)
