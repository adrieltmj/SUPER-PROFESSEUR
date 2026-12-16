"""V6 stage 05: bounded competence curriculum, without model calls."""
import json
import re
from collections import Counter,defaultdict
from copy import deepcopy
from fractions import Fraction
from .sapiens_curriculum import digest
from .sapiens_independent import validate_hash
from .sapiens_v4_cache import canonical
from .sapiens_v4_balanced import normalize
from .sapiens_v5_adaptive import tier,correct
from .sapiens_v5_retention import anchors,anchor_pairs
from .sapiens_v5_generalization import corrective_corpus
from .sapiens_v5_audit import evidence
from .sapiens_v6_methods import generate as methods,grade_method
from .sapiens_v6_objective import plan

MICRO_BATCHES=8
MAX_BATCHES=184
MIN_EVIDENCE=5
MASTERY=Fraction(4,5)

@canonical
def sources():
    """Replace, not append, the 320 method source examples."""
    originals=corrective_corpus()
    replacements={r["source_id"]:r for r in methods()}
    if len(replacements)!=320 or not set(replacements)<={r["id"] for r in originals}:
        raise ValueError("Incorrect method replacements")
    fresh=[replacements.get(r["id"],r) for r in originals]
    result={**anchors(),"corrective":fresh}
    all_rows=[r for rows in result.values() for r in rows]
    held={normalize(r["prompt"]) for rows in evidence().values() for r in rows}
    prompts=[normalize(r["prompt"]) for r in all_rows]
    if len(all_rows)!=736 or len(set(prompts))!=736 or len({r["id"] for r in all_rows})!=736 or set(prompts)&held:
        raise ValueError("Curriculum provenance mismatch")
    if Counter(r["language"] for r in fresh)!={"en":184,"fr":184} or any(r["split"]!="train" for r in all_rows):
        raise ValueError("Incorrect curriculum balance")
    return result

def level(row):
    if row["kind"]!="method":return tier(row)
    ops=len(re.findall(r"[+*/-]",row["expression"]))
    unused=len(row["unused_quantities"])
    return 2 if ops>=3 or (ops>=2 and unused) else 1 if ops>=2 or unused else 0

def skill(row):
    return (row["family"],row["language"])

def grade(row,output):
    if row["kind"]=="method":return grade_method(row,output)["correct"]
    return correct(row,output)

class Curriculum:
    """Training feedback is a proxy, never independent mastery certification."""
    def __init__(self):
        self._sources=sources()
        self.commitment=digest(self._sources)
        self._rows={r["id"]:r for r in self._sources["corrective"]}
        self._remaining=set(self._rows)
        self._anchors=anchor_pairs()
        self._coverage=Counter()
        self._levels=defaultdict(int)
        self._counts=defaultdict(lambda:[0,0])
        self._available=defaultdict(set)
        for r in self._rows.values():self._available[skill(r)].add(level(r))
        # Start at the simplest AVAILABLE structural level of each skill.
        self._levels.update({k:min(v) for k,v in self._available.items()})
        self._steps=0;self._pending=None;self._history=[];self._reason=None
        self._retained=None

    def next_block(self):
        if self._pending is not None or self._reason is not None:raise ValueError("Unexpected curriculum request")
        if self._steps==MAX_BATCHES:
            self._reason="budget_exhausted";return []
        selected={};coverage=self._coverage.copy()
        for lang in ("en","fr"):
            eligible=[k for k in self._remaining if self._rows[k]["language"]==lang and level(self._rows[k])<=self._levels[skill(self._rows[k])]]
            if len(eligible)<MICRO_BATCHES:
                self._reason="insufficient_unlocked_examples";return []
            picked=[]
            for _ in range(MICRO_BATCHES):
                def key(k):
                    r=self._rows[k];s=skill(r);t=level(r)
                    good,total=self._counts.get((s,t),(0,0))
                    return (coverage[s],Fraction(good+1,total+2),abs(self._levels[s]-t),digest([self.commitment,self._steps,k]))
                k=min(eligible,key=key);eligible.remove(k);picked.append(k)
                coverage[skill(self._rows[k])]+=1
            selected[lang]=picked
        batches=[];ids=[]
        for i,(en,fr) in enumerate(zip(selected["en"],selected["fr"])):
            ids.extend((en,fr))
            batch=deepcopy(self._anchors[self._steps+i])+[{"source":"corrective","id":en},{"source":"corrective","id":fr}]
            shift=(self._steps+i)%4;batch=batch[shift:]+batch[:shift]
            plan(batch,"supervised")
            batches.append(batch)
        self._pending=(ids,deepcopy(batches),coverage)
        return deepcopy(batches)

    def observe(self,report,retained_adapter_sha256):
        if self._pending is None:raise ValueError("No pending block")
        validate_hash(retained_adapter_sha256)
        ids,batches,coverage=self._pending
        rows=[self._rows[k] for k in ids]
        if not isinstance(report,dict) or report.get("suite_sha256")!=digest(rows):raise ValueError("Feedback commitment mismatch")
        observed=report.get("adapter_sha256");validate_hash(observed)
        records=report.get("records")
        if not isinstance(records,list) or len(records)!=len(ids):raise ValueError("Incomplete feedback")
        grades=[]
        for r,o in zip(rows,records):
            if not isinstance(o,dict) or o.get("id")!=r["id"] or o.get("completed") is not True or not isinstance(o.get("output"),str) or not o["output"].strip() or len(o["output"])>4096:
                raise ValueError("Invalid feedback")
            grades.append(grade(r,o["output"]))
        rollback=observed!=retained_adapter_sha256
        advances=[]
        if rollback:
            self._counts.clear()
            self._levels.update({k:min(v) for k,v in self._available.items()})
        else:
            for r,ok in zip(rows,grades):
                k=(skill(r),level(r));v=self._counts[k];v[0]+=int(ok);v[1]+=1
            for s in sorted({skill(r) for r in rows}):
                t=self._levels[s];good,total=self._counts[s,t]
                higher=sorted(x for x in self._available[s] if x>t)
                if higher and total>=MIN_EVIDENCE and Fraction(good,total)>=MASTERY:
                    self._levels[s]=higher[0];advances.append({"family":s[0],"language":s[1],"from":t,"to":higher[0]})
        self._coverage=coverage;self._remaining.difference_update(ids);self._steps+=len(batches)
        self._retained=retained_adapter_sha256
        self._history.append({"step":self._steps,"batches_sha256":digest(batches),"feedback_sha256":digest(report),
            "observed_adapter_sha256":observed,"retained_adapter_sha256":retained_adapter_sha256,
            "rollback":rollback,"correct":sum(grades),"total":len(grades),"advances":advances,
            "levels":dict(Counter(level(r) for r in rows))})
        self._pending=None
        if self._steps==MAX_BATCHES:self._reason="budget_exhausted"

    def manifest(self):
        return {"corpus_sha256":self.commitment,"steps_planned_and_observed":self._steps,
                "remaining_corrective":len(self._remaining),"pending":self._pending is not None,
                "stop_reason":self._reason,"retained_adapter_sha256":self._retained,
                "skills":[{"family":s[0],"language":s[1],"unlocked_level":self._levels[s],
                    "exposures":self._coverage[s],"evidence":[{"level":t,"correct":self._counts.get((s,t),(0,0))[0],
                    "total":self._counts.get((s,t),(0,0))[1]} for t in sorted(self._available[s])]} for s in sorted(self._available)],
                "history":deepcopy(self._history),"training_feedback_only":True,
                "independent_mastery_verified":False,"training_performed_by_planner":False,"release_ready":False}

def simulate(wrong=False):
    c=Curriculum();lookup={r["id"]:r for r in sources()["corrective"]};h="a"*64
    while c.manifest()["stop_reason"] is None:
        batches=c.next_block()
        if not batches:break
        rows=[]
        for batch in batches:
            rows.extend(sorted((lookup[x["id"]] for x in batch if x["source"]=="corrective"),key=lambda r:r["language"]))
        c.observe({"suite_sha256":digest(rows),"adapter_sha256":h,"records":[{"id":r["id"],"completed":True,"output":"UNSUPPORTED" if wrong else r["chosen"]} for r in rows]},h)
    return c.manifest()

if __name__=="__main__":print(json.dumps({"all_correct":simulate(),"all_wrong":simulate(True)},indent=2))
