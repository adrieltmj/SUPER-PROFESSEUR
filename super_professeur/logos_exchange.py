"""Offline two-way LOGOS exchange: bounded lesson requests and correlated responses.

This protocol authenticates neither endpoint. The caller must preserve its own
request and use an authenticated transport in a deployment. No execution,
network calls, arbitrary teacher admission, or training occurs here.
"""
import hashlib
import json
from collections import Counter
from .logos_link import encode, decode
from .logos_adaptive import plan
from .logos_teacher import TOPICS, LANGUAGES, pack_curriculum, verified_examples

SOURCE = "logos-student-request-v1"
CELLS = tuple((t,l) for t in TOPICS for l in LANGUAGES)

def _canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)

def make_request(predictions, budget=32):
    """Send only aggregate diagnostic counts, never held-out questions or answers."""
    p=plan(predictions,budget)
    counts=Counter((r["topic"],r["language"]) for r in p["selected"])
    records=[]
    for cell in p["diagnosis"]:
        t,l=cell["topic"],cell["language"]
        payload={k:cell[k] for k in ("correct","wrong","missing")}
        payload["count"]=counts[t,l]
        records.append({"k":"Q","d":t,"l":l,"s":SOURCE,"t":_canonical(payload)})
    return encode(records)

def read_request(packet):
    items=decode(packet)
    if len(items)!=len(CELLS):
        raise ValueError("Expected one request per topic and language")
    counts={}
    for item in items:
        r=item["record"]
        k=(r["d"],r["l"])
        if r["k"]!="Q" or r["s"]!=SOURCE or k not in CELLS or k in counts:
            raise ValueError("Invalid request record")
        p=json.loads(r["t"])
        if type(p) is not dict or set(p)!={"correct","wrong","missing","count"} or _canonical(p)!=r["t"]:
            raise ValueError("Invalid request fields")
        if any(type(p[x]) is not int or not 0<=p[x]<=6 for x in ("correct","wrong","missing")):
            raise ValueError("Invalid diagnostic counts")
        if sum(p[x] for x in ("correct","wrong","missing"))!=6:
            raise ValueError("Inconsistent diagnostic counts")
        if type(p["count"]) is not int or not 1<=p["count"]<=24:
            raise ValueError("Invalid lesson count")
        counts[k]=p["count"]
    if not 8<=sum(counts.values())<=192:
        raise ValueError("Invalid total lesson count")
    return counts

def answer_request(packet):
    """Teacher serves only verified templates; no arbitrary prompt execution."""
    counts=read_request(packet)
    source=pack_curriculum()["train"]
    rows=verified_examples(source,"train")
    records={item["id"]:item["record"] for item in decode(source)}
    selected=[]
    for k in CELLS:
        bucket=[r for r in rows if (r["topic"],r["language"])==k]
        count=counts[k]
        selected.extend(records[bucket[i*len(bucket)//count]["id"]] for i in range(count))
    return {"request_sha256":hashlib.sha256(packet).hexdigest(),
            "lesson_packet":encode(selected)}

def accept_response(request,response):
    """Bind reply to the locally retained request and exact approved curriculum."""
    if type(response) is not dict or set(response)!={"request_sha256","lesson_packet"}:
        raise ValueError("Invalid response")
    expected=answer_request(request)
    if response["request_sha256"]!=expected["request_sha256"]:
        raise ValueError("Request correlation failed")
    rows=verified_examples(response["lesson_packet"],"train")
    if response["lesson_packet"]!=expected["lesson_packet"]:
        raise ValueError("Unexpected lessons")
    return {"request_sha256":expected["request_sha256"],"rows":rows,
            "accepted":len(rows),"training_performed":False,
            "automatic_promotion":False}
