"""V5 stage 03: bounded adaptive training-order planner, not a trainer."""
from collections import Counter,defaultdict
from copy import deepcopy
from fractions import Fraction
import re
from .sapiens_curriculum import digest
from .sapiens_independent import number
from .sapiens_training import score
from .sapiens_indexed import quantities
from .sapiens_v4_cache import canonical
from .sapiens_v4_balanced import normalize
from .sapiens_v4_rehearsal import corpus as v4_corpus
from .sapiens_v4_evidence import historical_prompts
from .sapiens_v5_retention import anchors,anchor_pairs,reserved_prompts

BLOCKS=4
BATCHES_PER_BLOCK=46
NEW_PER_LANGUAGE=184
TIER_TARGETS=(0,1,1,2)

@canonical
def exclusions():
    return reserved_prompts()|historical_prompts(v4_corpus())

def tier(row):
    """Structural proxy, not measured cognitive difficulty."""
    kind=row["kind"]
    if kind=="indexed":
        expr=row["chosen"]
        ops=len(re.findall(r"[+*/-]",expr))
        unused=len(quantities(row["question"]))-len(set(re.findall(r"N[0-9]+",expr)))
        if unused<0:raise ValueError("Invalid quantity roles")
        return 2 if ops>=3 or (ops>=2 and unused>=1) else 1 if ops>=2 or unused>=1 else 0
    if kind=="rational":
        value=number(row["chosen"])
        return 2 if value.denominator!=1 else 1 if abs(value)>=100 else 0
    if kind=="exact" and row["chosen"] in ("YES","NO","UNKNOWN"):
        return 1 if row["chosen"]=="UNKNOWN" else 0
    raise ValueError("Unsupported training target")

def correct(row,output):
    if row["kind"]=="indexed":return bool(score(output,row)["correct"])
    if row["kind"]=="exact":return output.strip()==row["chosen"]
    try:return number(output)==number(row["chosen"])
    except ValueError:return False

def validate_new(rows):
    if not isinstance(rows,list) or len(rows)!=368:raise ValueError("Expected 368 corrective training rows")
    prompts=set();ids=set();languages=Counter();held=exclusions()
    for r in rows:
        if not isinstance(r,dict) or r.get("split")!="train" or r.get("language") not in ("en","fr"):
            raise ValueError("Invalid training provenance")
        for k in ("id","family","question","prompt","chosen","kind"):
            if not isinstance(r.get(k),str) or not r[k].strip() or len(r[k])>4096:raise ValueError("Invalid training field")
        if r["id"]!=digest({k:v for k,v in r.items() if k!="id"}):raise ValueError("Invalid row commitment")
        p=normalize(r["prompt"])
        if p in held or p in prompts or r["id"] in ids:raise ValueError("Training overlap")
        if not correct(r,r["chosen"]):raise ValueError("Invalid reference answer")
        tier(r)
        prompts.add(p);ids.add(r["id"]);languages[r["language"]]+=1
    if languages!={"en":NEW_PER_LANGUAGE,"fr":NEW_PER_LANGUAGE}:raise ValueError("Unbalanced language budget")
    return digest(rows)

class AdaptiveSchedule:
    """Use only completed training-block outputs to prioritize unused rows."""
    def __init__(self,rows):
        self.commitment=validate_new(rows)
        self._rows={r["id"]:deepcopy(r) for r in rows}
        self._remaining=set(self._rows)
        self._pairs=anchor_pairs()
        self._errors=defaultdict(lambda:[0,0])
        self._pending=None
        self._history=[]
        self._block=0

    def next_block(self):
        if self._pending is not None or self._block>=BLOCKS:raise ValueError("Unexpected block request")
        target=TIER_TARGETS[self._block]
        selected={}
        for lang in ("en","fr"):
            pool=[self._rows[k] for k in self._remaining if self._rows[k]["language"]==lang]
            def key(r):
                wrong,total=self._errors.get((r["family"],lang),(0,0))
                # Beta(1,1) smoothing prevents one error from implying certainty.
                return (abs(tier(r)-target),-Fraction(wrong+1,total+2),digest([self.commitment,self._block,r["id"]]))
            selected[lang]=sorted(pool,key=key)[:BATCHES_PER_BLOCK]
            if len(selected[lang])!=BATCHES_PER_BLOCK:raise ValueError("Insufficient unused rows")
        batches=[];ids=[]
        start=self._block*BATCHES_PER_BLOCK
        for i,(en,fr) in enumerate(zip(selected["en"],selected["fr"])):
            ids.extend((en["id"],fr["id"]))
            batch=deepcopy(self._pairs[start+i])+[{"source":"corrective","id":en["id"]},{"source":"corrective","id":fr["id"]}]
            # Alternate positions deterministically, preserving two anchors.
            shift=(start+i)%4
            batches.append(batch[shift:]+batch[:shift])
        self._remaining.difference_update(ids)
        self._pending=(ids,deepcopy(batches))
        return deepcopy(batches)

    def observe(self,records):
        if self._pending is None:raise ValueError("No active training block")
        ids,batches=self._pending
        if not isinstance(records,list) or len(records)!=len(ids):raise ValueError("Incomplete training observations")
        grades=[]
        for k,record in zip(ids,records):
            if not isinstance(record,dict) or record.get("id")!=k or record.get("completed") is not True or not isinstance(record.get("output"),str) or not record["output"].strip() or len(record["output"])>4096:raise ValueError("Invalid training observation")
            grades.append(correct(self._rows[k],record["output"]))
        for k,ok in zip(ids,grades):
            r=self._rows[k];counts=self._errors[r["family"],r["language"]]
            counts[0]+=int(not ok);counts[1]+=1
        self._history.append({"block":self._block+1,"batch_sha256":digest(batches),"observations_sha256":digest(records),
            "correct":sum(grades),"total":len(grades),"tiers":dict(Counter(tier(self._rows[k]) for k in ids))})
        self._pending=None;self._block+=1

    def manifest(self):
        return {"corpus_sha256":self.commitment,"blocks":deepcopy(self._history),"completed_blocks":self._block,
            "remaining_new_examples":len(self._remaining),"pending":self._pending is not None,
            "finished":self._block==BLOCKS and not self._remaining and self._pending is None,
            "anchors_per_batch":2,"new_per_batch":2,"max_batches":184,
            "difficulty_proxy":"operations, unused quantities, answer structure and magnitude",
            "feedback_scope":"corrective training rows only","independent_validation":False,
            "training_performed_by_planner":False,"release_ready":False}
