"""Bounded adaptive teacher: development probes only; never expose final evaluation to training."""
from collections import defaultdict
from fractions import Fraction
import re
from .logos_teacher import TOPICS, LANGUAGES, pack_curriculum, verified_examples

def _answer(value, topic):
    if type(value) is not str or len(value)>128:
        return None
    text=value.strip()
    if topic=="kinetic_energy":
        if not text.endswith(" J"):
            return None
        text=text[:-2]
    # Reject exponent notation and other unbounded numeric representations.
    if not re.fullmatch(r'[+-]?(?:[0-9]{1,32}(?:\.[0-9]{1,32})?|[0-9]{1,32}/[0-9]{1,32})', text):
        return None
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None

def diagnose(predictions):
    """Use validation as a development set, never the held-out transfer set."""
    if type(predictions) is not dict:
        raise ValueError("Expected id-to-answer mapping")
    probes=verified_examples(pack_curriculum()["validation"],"validation")
    allowed={r["id"] for r in probes}
    if not set(predictions)<=allowed:
        raise ValueError("Unexpected probe ID")
    cells=defaultdict(lambda: {"correct":0,"wrong":0,"missing":0})
    for r in probes:
        cell=cells[(r["topic"],r["language"])]
        if r["id"] not in predictions:
            cell["missing"]+=1
            continue
        result=_answer(predictions[r["id"]],r["topic"])
        expected=_answer(r["expected"],r["topic"])
        cell["correct" if result is not None and result==expected else "wrong"]+=1
    return [{"topic":t,"language":l,**cells[t,l]} for t in TOPICS for l in LANGUAGES]

def plan(predictions, budget=32):
    """Select a bounded set of existing verified train rows, no evaluation rows."""
    if type(budget) is not int or not 8<=budget<=192:
        raise ValueError("Budget must be 8..192")
    cells=diagnose(predictions)
    train=verified_examples(pack_curriculum()["train"],"train")
    buckets={(t,l):[] for t in TOPICS for l in LANGUAGES}
    for r in train:
        if not r["training_eligible"]:
            raise ValueError("Unexpected training eligibility")
        buckets[r["topic"],r["language"]].append(r)
    # Preserve minimum coverage in every cell; weight additional slots by observed
    # errors and uncertainty. All correct does not establish mastery beyond probes.
    weights={(c["topic"],c["language"]):1+c["wrong"]+c["missing"] for c in cells}
    counts={k:1 for k in buckets}
    for _ in range(budget-len(counts)):
        k=max((k for k in counts if counts[k]<len(buckets[k])),
              key=lambda k:(Fraction(weights[k],counts[k]+1),-list(counts).index(k)))
        counts[k]+=1
    selected=[]
    for k,rows in buckets.items():
        # Deterministic spread across available training cases.
        count=counts[k]
        selected.extend(rows[(i*len(rows))//count] for i in range(count))
    return {"diagnosis":cells,"selected":selected,"budget":budget,
            "held_out_used":False,"automatic_promotion":False,
            "scope":"development probes; template arithmetic only"}
