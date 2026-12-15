"""Optional local dense embeddings; no remote model or automatic download."""
import math
from pathlib import Path
from .prometheus_documents import passages
from .prometheus_publications import evidence

def unit(vector):
    if not isinstance(vector,(tuple,list)) or not 1<=len(vector)<=2048 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>1e6 for x in vector):
        raise ValueError("Invalid embedding")
    norm=math.sqrt(math.fsum(x*x for x in vector))
    if not norm:raise ValueError("Zero embedding")
    return [x/norm for x in vector]

def search(documents,owner,query,encoder,limit=10):
    if not isinstance(query,str) or not query.strip() or len(query)>300 or type(limit) is not int or not 1<=limit<=20:
        raise ValueError("Invalid neural search")
    items=[];truncated=False
    for _,(r,h) in sorted(documents._verified_records(owner).items()):
        for a,b,_ in passages(r["text"]):
            if len(items)>=128:truncated=True;break
            items.append(evidence(r,h,a,b))
        if truncated:break
    if not items:return {"results":[],"passages_indexed":0,"truncated":False,"scientific_claim_verified":False}
    vectors=encoder([query])
    if len(vectors)!=1:raise ValueError("Query embedding count mismatch")
    q=unit(vectors[0]);results=[]
    for offset in range(0,len(items),8):
        batch=items[offset:offset+8]
        vectors=encoder([r["excerpt"] for r in batch])
        if len(vectors)!=len(batch):raise ValueError("Embedding count mismatch")
        for item,raw in zip(batch,vectors):
            v=unit(raw)
            if len(v)!=len(q):raise ValueError("Embedding dimension mismatch")
            score=max(-1.0,min(1.0,math.fsum(a*b for a,b in zip(q,v))))
            results.append(item|{"cosine":round(score,8),"scientific_claim_verified":False})
    return {"results":sorted(results,key=lambda r:(-r["cosine"],r["doi"],r["start"]))[:limit],
            "passages_indexed":len(items),"truncated":truncated,"method":"local_dense_cosine",
            "scientific_claim_verified":False,"semantic_quality_certified":False,"persistent_index":False}

class LocalEncoder:
    def __init__(self,path):
        path=Path(path)
        if not path.is_dir():raise ValueError("Trusted local encoder directory required")
        import torch
        from transformers import AutoTokenizer,AutoModel
        torch.set_num_threads(2)
        self.torch=torch
        options={"local_files_only":True,"trust_remote_code":False}
        self.tokenizer=AutoTokenizer.from_pretrained(str(path.resolve()),**options)
        self.model=AutoModel.from_pretrained(str(path.resolve()),use_safetensors=True,**options).cpu().eval()
    def __call__(self,texts):
        if not 1<=len(texts)<=8 or any(not isinstance(t,str) or len(t)>800 for t in texts):
            raise ValueError("Invalid embedding batch")
        batch=self.tokenizer(texts,padding=True,truncation=False,return_tensors="pt")
        if batch["input_ids"].shape[1]>512 or batch["input_ids"].shape[1]>getattr(self.model.config,"max_position_embeddings",512):
            raise ValueError("Encoder token budget exceeded")
        with self.torch.inference_mode():
            hidden=self.model(**batch).last_hidden_state
            mask=batch["attention_mask"].unsqueeze(-1)
            values=(hidden*mask).sum(1)/mask.sum(1).clamp(min=1)
        return values.float().tolist()
