"""Experimental hybrid search, not a semantic certificate or a neural training gain.

Generate ordered binary trees from quantity labels, never from reference answers.
The model ranks legal candidates. Only arithmetic is verified; unsupported
structures and ties abstain. No changes to normal inference or direct evaluation.
"""
import math
from functools import lru_cache
from .sapiens_indexed import quantities, inspect
from .sapiens import ReasoningError

OPS=("+","-","*","/")
MAX_CANDIDATES=336
MAX_QUANTITIES=4

@lru_cache(maxsize=16)
def _trees(start,end):
    if end-start==1:return ("N"+str(start),)
    return tuple("("+left+op+right+")"
                 for split in range(start+1,end)
                 for left in _trees(start,split)
                 for right in _trees(split,end)
                 for op in OPS)

def candidates(question):
    rows=quantities(question)
    n=len(rows)
    if not 2<=n<=MAX_QUANTITIES:return []
    expressions=[s[1:-1] for s in _trees(1,n+1)]
    # The percentage grammar is generic, and only available when explicitly licensed.
    import re
    if n==2 and ("%" in question or re.search(r"\b(?:percent|percentage|pour cent|pourcentage)\b",question,re.I)):
        expressions.extend(("N1*N2/100","N1-N1*N2/100","N1+N1*N2/100"))
    if len(expressions)>MAX_CANDIDATES:raise ReasoningError("Search budget exceeded")
    valid=[]
    for expression in expressions:
        try:result=inspect(expression,question)
        except (ReasoningError,ValueError,TypeError,ZeroDivisionError):continue
        if result["status"]=="candidate":valid.append(expression)
    return valid

def rank(question,scorer,*,min_margin=0.02):
    """The scorer receives only the question and expressions, never labels/answers."""
    if not math.isfinite(min_margin) or min_margin<0:raise ValueError("Invalid margin")
    options=candidates(question)
    base={"semantic_verified":False,"eligible_for_teaching_as_fact":False,
          "method":"bounded_hybrid_search","candidate_count":len(options)}
    if not options:return {**base,"status":"unsupported_search_scope"}
    scores=list(scorer(question,tuple(options)))
    if len(scores)!=len(options) or any(not math.isfinite(x) for x in scores):
        raise ValueError("Invalid ranking scores")
    ranked=sorted(zip(options,scores),key=lambda x:-x[1])
    best,confidence=ranked[0]
    # Distinct syntax can denote the same result; do not use answer labels to break ties.
    margin=confidence-ranked[1][1] if len(ranked)>1 else None
    if margin is not None and margin<=min_margin:
        return {**base,"status":"ambiguous_ranking","margin":margin}
    checked=inspect(best,question)
    return {**base,"status":"candidate","expression":best,"answer":checked["answer"],
            "arithmetic_checked":True,"margin":margin,"trace":checked["trace"]}

def neural_scorer(cpu,question,options):
    """Batched, bounded CPU likelihood ranking using the existing model contract."""
    import json
    from .sapiens_indexed import PROMPT
    from .sapiens_training import encode,completion_logprob
    if not 1<=len(options)<=MAX_CANDIDATES:raise ValueError("Invalid search size")
    torch=cpu.torch
    prompt=PROMPT+json.dumps({"question":question,"quantities":quantities(question)},ensure_ascii=False)
    pad=cpu.tokenizer.pad_token_id
    if pad is None:pad=cpu.tokenizer.eos_token_id
    scores=[]
    with cpu._lock,torch.inference_mode():
        for start in range(0,len(options),4):
            encoded=[encode(cpu.tokenizer,{"prompt":prompt,"chosen":s}) for s in options[start:start+4]]
            length=max(len(x) for x,_ in encoded)
            inputs=torch.tensor([x+[pad]*(length-len(x)) for x,_ in encoded])
            labels=torch.tensor([y+[-100]*(length-len(y)) for _,y in encoded])
            attention=torch.tensor([[1]*len(x)+[0]*(length-len(x)) for x,_ in encoded])
            logits=cpu.model(input_ids=inputs,attention_mask=attention,use_cache=False).logits
            scores.extend(completion_logprob(torch,logits,labels).tolist())
    return scores
