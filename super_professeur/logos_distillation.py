"""Response-based distillation input compiler; no model training or paid API calls."""
import hashlib
import json
from .logos_adaptive import plan
from .logos_teacher import pack_curriculum, verified_examples

MAX_LENGTH = 512
MAX_TOKENS = 98304

def compile_example(tokenizer, row, max_length=MAX_LENGTH):
    if type(max_length) is not int or not 16<=max_length<=MAX_LENGTH:
        raise ValueError("Invalid sequence limit")
    if row.get("split")!="train" or row.get("training_eligible") is not True:
        raise ValueError("Only verified training rows may enter distillation")
    # Source data must match a regenerated trusted record, including metadata.
    trusted={r["id"]:r for r in verified_examples(pack_curriculum()["train"],"train")}
    if trusted.get(row.get("id"))!=row:
        raise ValueError("Untrusted training row")
    return _encode(tokenizer,row,max_length)

def _encode(tokenizer,row,max_length):
    prefix=list(tokenizer.apply_chat_template(
        [{"role":"user","content":row["prompt"]}],tokenize=True,add_generation_prompt=True))
    answer=list(tokenizer.encode(row["chosen"],add_special_tokens=False))
    eos=tokenizer.eos_token_id
    if not prefix or not answer or type(eos) is not int or eos<0:
        raise ValueError("Missing prompt, completion or EOS")
    if any(type(t) is not int or t<0 for t in prefix+answer):
        raise ValueError("Invalid tokenizer output")
    tail=answer+[eos]
    if len(prefix)+len(tail)>max_length:
        raise ValueError("Sequence exceeds limit; no silent truncation")
    return {"id":row["id"],"input_ids":prefix+tail,
            "labels":[-100]*len(prefix)+tail,
            "attention_mask":[1]*(len(prefix)+len(tail))}

def prepare(tokenizer,predictions,*,examples=32,token_budget=16384,max_length=MAX_LENGTH,strategy="adaptive"):
    """Compile equal-example-count baseline or adaptive arm. Reject overspending."""
    if type(token_budget) is not int or not 1<=token_budget<=MAX_TOKENS:
        raise ValueError("Invalid token budget")
    if type(max_length) is not int or not 16<=max_length<=MAX_LENGTH:
        raise ValueError("Invalid sequence limit")
    if strategy not in ("adaptive","uniform"):
        raise ValueError("Unknown selection strategy")
    # Both arms validate the actual diagnostics, but the baseline ignores them.
    actual=plan(predictions,examples)
    selected=actual["selected"] if strategy=="adaptive" else plan({},examples)["selected"]
    trusted={r["id"]:r for r in verified_examples(pack_curriculum()["train"],"train")}
    rows=[]
    total=0
    for row in selected:
        if trusted.get(row["id"])!=row:
            raise ValueError("Untrusted selected row")
        encoded=_encode(tokenizer,row,max_length)
        total+=len(encoded["input_ids"])
        if total>token_budget:
            raise ValueError("Token budget exceeded; reduce examples explicitly")
        rows.append(encoded)
    if len({r["id"] for r in rows})!=examples:
        raise ValueError("Duplicate training example")
    raw=json.dumps(rows,sort_keys=True,separators=(",",":")).encode()
    return {"rows":rows,"manifest":{"strategy":strategy,"examples":len(rows),
             "input_tokens":total,"supervised_tokens":sum(sum(x!=-100 for x in r["labels"]) for r in rows),
             "token_budget":token_budget,"max_length":max_length,
             "sha256":hashlib.sha256(raw).hexdigest(),"held_out_used":False,
             "training_performed":False,"automatic_promotion":False}}
