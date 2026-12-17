"""Read-only synthetic neural baseline. Never trains or starts a cloud machine."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from fractions import Fraction
from . import logos_frontier_logic as logic
from . import logos_frontier_math as math
from . import logos_frontier_science as science
from . import logos_frontier_causal as causal
from . import logos_frontier_abstract as abstract

DOMAINS={"logic":logic,"math":math,"science":science,"causal":causal,"abstract":abstract}

def suite(seed=20261217,count=36):
    if type(count) is not int or not 1<=count<=36:
        raise ValueError("count must be 1..36")
    groups={}
    for offset,(domain,module) in enumerate(DOMAINS.items()):
        rows=[]
        for item in module.cases(seed+offset,count):
            if domain=="logic":
                ident,prompt,expected=item
                category="entailment"
            else:
                ident,category,prompt,expected=item
            rows.append((domain,ident,category,prompt,expected))
        groups[domain]=rows
    # Interleave domains so a partial session covers every domain.
    return [groups[d][i] for i in range(count) for d in DOMAINS]

def diagnose(generate,*,seed=20261217,count=36,seconds=900,clock=time.monotonic):
    if type(seconds) is not int or not 1<=seconds<=1500:
        raise ValueError("invalid time budget")
    cases=suite(seed,count)
    started=clock()
    rows=[]
    for domain,ident,category,prompt,expected in cases:
        if clock()-started>=seconds:
            break
        row=dict(domain=domain,id=ident,category=category,
                 prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                 expected=str(expected))
        t=clock()
        try:
            answer=generate(prompt)
            if not isinstance(answer,str) or len(answer)>20000:
                raise ValueError("invalid response")
            passed=math.grade(answer,expected) if isinstance(expected,Fraction) else (
                answer.strip()==expected if domain=="abstract" else answer.strip().upper()==expected)
            row.update(answer=answer,passed=passed,
                       error_kind=None if passed else ("empty" if not answer.strip() else "incorrect_or_format"))
        except Exception as exc:
            row.update(passed=False,error_kind="inference_error",exception=type(exc).__name__)
        row["seconds"]=round(clock()-t,6)
        rows.append(row)
        if row["error_kind"]=="inference_error":
            break
    domains={}
    for domain in DOMAINS:
        subset=[r for r in rows if r["domain"]==domain]
        domains[domain]=dict(planned=count,attempted=len(subset),
            completed=sum(r["error_kind"]!="inference_error" for r in subset),
            passed=sum(r["passed"] for r in subset))
    return dict(seed=seed,planned=len(cases),attempted=len(rows),
        completed=sum(r["error_kind"]!="inference_error" for r in rows),
        passed=sum(r["passed"] for r in rows),domains=domains,rows=rows,
        elapsed_seconds=round(clock()-started,6),
        scope="synthetic diagnostic; not independent held-out",
        training_authorized=False,frontier_capability_certified=False)

def run_local(base,*,device="cpu",seed=20261217,count=36,seconds=900,allow_inference=False):
    if allow_inference is not True:
        raise PermissionError("explicit inference approval required")
    if device not in {"cpu","cuda"}:
        raise ValueError("invalid device")
    if type(seconds) is not int or not 1<=seconds<=1500:
        raise ValueError("invalid time budget")
    suite(seed,count)
    started=time.monotonic()
    root=Path(base).resolve(strict=True)
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    if device=="cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    tok=AutoTokenizer.from_pretrained(str(root),local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(str(root),local_files_only=True,
        trust_remote_code=False,use_safetensors=True).to(device).eval()
    if device=="cuda":
        torch.cuda.reset_peak_memory_stats()
    def generate(prompt):
        ids=tok.apply_chat_template([{"role":"user","content":prompt}],
            tokenize=True,add_generation_prompt=True,return_tensors="pt").to(device)
        if ids.ndim!=2 or ids.shape[1]>2048:
            raise ValueError("unsupported input size")
        with torch.inference_mode():
            output=model.generate(input_ids=ids,attention_mask=torch.ones_like(ids),
                do_sample=False,max_new_tokens=64,max_time=max(.01,seconds-(time.monotonic()-started)),
                pad_token_id=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id)
        return tok.decode(output[0,ids.shape[1]:],skip_special_tokens=True)
    remaining=int(seconds-(time.monotonic()-started))
    if remaining<1:
        raise TimeoutError("budget exhausted while loading")
    report=diagnose(generate,seed=seed,count=count,seconds=remaining)
    report.update(device=device,parameter_count=sum(p.numel() for p in model.parameters()),
        architecture=type(model).__name__,tokenizer_size=len(tok),
        total_elapsed_seconds=round(time.monotonic()-started,6),
        peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated() if device=="cuda" else None,
        checkpoint_integrity_verified=False)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base")
    p.add_argument("--device",choices=["cpu","cuda"],default="cpu")
    p.add_argument("--seed",type=int,default=20261217)
    p.add_argument("--count",type=int,default=36)
    p.add_argument("--seconds",type=int,default=900)
    p.add_argument("--allow-inference",action="store_true")
    a=p.parse_args()
    print(json.dumps(run_local(a.base,device=a.device,seed=a.seed,count=a.count,
        seconds=a.seconds,allow_inference=a.allow_inference),indent=2))

if __name__=="__main__":
    main()
