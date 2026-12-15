"""Owner-scoped extractive reading dossier and explicit quantitative comparisons."""
import re
from fractions import Fraction as F
from .prometheus import tokens
from .prometheus_publications import evidence,HEADINGS
from .prometheus_documents import passages
from .prometheus_evolution import LINE,UNITS
from .science import digest

def classify(text):
    headings=[]
    for m in re.finditer(r"(?m)^[^\n]{1,80}$",text):
        label=re.sub(r"^\s*\d+(?:\.\d+)*[.)]?\s+","",m[0]).strip().rstrip(":").casefold()
        if label in HEADINGS:headings.append((m.start(),m.end(),HEADINGS[label]))
    return headings

def dossier(documents,owner,doi,query,limit=12):
    if not isinstance(query,str) or not query.strip() or len(query)>300 or type(limit) is not int or not 1<=limit<=20:
        raise ValueError("Invalid reading query")
    records=documents._verified_records(owner)
    if doi not in records:raise LookupError("Document unavailable")
    r,h=records[doi];text=r["text"];q=tokens(query)
    if not q:raise ValueError("Search terms required")
    headings=classify(text);ranges=[]
    if not headings:ranges=[(0,len(text),"unclassified")]
    else:
        if headings[0][0]>0:ranges.append((0,headings[0][0],"unclassified"))
        ranges.extend((end,headings[i+1][0] if i+1<len(headings) else len(text),kind) for i,(_,end,kind) in enumerate(headings))
    matched=[];available=set()
    for start,end,kind in ranges:
        available.add(kind)
        for a,b,excerpt in passages(text[start:end]):
            overlap=q&tokens(excerpt)
            if overlap:
                matched.append(evidence(r,h,start+a,start+b)|{"section":kind,"matched_terms":sorted(overlap),"score":len(overlap)})
    # Surface coverage, not interpretation. Prefer one match per section before filling.
    matched.sort(key=lambda x:(-x["score"],x["start"]))
    chosen=[];covered=set()
    for row in matched:
        if row["section"] not in covered and len(chosen)<limit:
            chosen.append(row);covered.add(row["section"])
    chosen.extend(row for row in matched if row not in chosen and len(chosen)<limit)
    data={"doi":doi,"document_sha256":h,"query":query,"evidence":chosen,
          "sections_present":sorted(available),"sections_matched":sorted({r["section"] for r in chosen}),
          "method":"section_diverse_exact_passages","full_document_understood":False,
          "scientific_claim_verified":False,"eligible_for_training":False}
    return data|{"report_sha256":digest(data)}

def measurement_rows(r,h):
    rows=[]
    for m in LINE.finditer(r["text"]):
        unit,scale=UNITS[m[4]];v=F(m[2])*scale
        u=F(m[3])*scale if m[3] is not None else None
        if u is not None and u<0:continue
        rows.append(evidence(r,h,*m.span())|{"label":" ".join(m[1].casefold().split()),"normalized_unit":unit,
                    "value":str(v),"uncertainty":str(u) if u is not None else None})
        if len(rows)>=40:break
    return rows

def measurements(documents,owner,doi):
    records=documents._verified_records(owner)
    if doi not in records:raise LookupError("Document unavailable")
    r,h=records[doi]
    return {"doi":doi,"document_sha256":h,"measurements":measurement_rows(r,h),"method":"explicit_label_value_unit_lines",
            "scientific_claim_verified":False}

def compare(documents,owner,left,right,left_start,right_start):
    if left==right or any(type(v) is not int or v<0 for v in (left_start,right_start)):raise ValueError("Distinct documents and exact offsets required")
    records=documents._verified_records(owner,(left,right))
    if left not in records or right not in records:raise LookupError("Document unavailable")
    def pick(doi,start):
        matches=[x for x in measurement_rows(*records[doi]) if x["start"]==start]
        if len(matches)!=1:raise LookupError("Measurement unavailable")
        return matches[0]
    a,b=pick(left,left_start),pick(right,right_start)
    if (a["label"],a["normalized_unit"])!=(b["label"],b["normalized_unit"]):
        status="not_comparable_label_or_unit";delta=None;intervals=None
    else:
        x,y=F(a["value"]),F(b["value"]);delta=str(y-x)
        if a["uncertainty"] is None or b["uncertainty"] is None:
            status="missing_uncertainty";intervals=None
        else:
            u,v=F(a["uncertainty"]),F(b["uncertainty"])
            intervals=[[str(x-u),str(x+u)],[str(y-v),str(y+v)]]
            status="disjoint_declared_intervals" if x+u<y-v or y+v<x-u else "overlapping_declared_intervals"
    data={"left":a,"right":b,"status":status,"difference_right_minus_left":delta,"intervals":intervals,
          "experimental_context_verified":False,"uncertainty_definition_verified":False,
          "contradiction_verified":False,"requires_human_review":True}
    return data|{"report_sha256":digest(data)}
