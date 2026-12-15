"""Bounded evidence graph; co-occurrence and explicit numeric conflict candidates."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
import re
from .prometheus_vectors import features

METHOD="document_cooccurrence_v1"
# Deliberately narrow: standalone labelled quantities with the same unit.
QUANTITY=re.compile(r"(?m)^([A-Za-z][A-Za-z0-9_ -]{0,59})[ \t]*=[ \t]*([+-]?[0-9]{1,12}(?:\.[0-9]{1,8})?)[ \t]+(kg|g|m|cm|s|ms|K|Pa|J|W|N|Hz)[ \t]*$")

def evidence(doi,checksum,start,end,excerpt):
    return {"doi":doi,"document_sha256":checksum,"start":start,"end":end,"excerpt":excerpt}

def graph(records,passages,query=None,limit=30):
    if type(limit) is not int or not 1<=limit<=60 or (query is not None and (not isinstance(query,str) or not 1<=len(query)<=300)):
        raise ValueError("Invalid graph bounds")
    q=set(features(query)) if query is not None else None
    edges={}
    for doi,(data,checksum) in sorted(records.items()):
        for start,end,text in passages(data["text"]):
            counts=features(text)
            terms=sorted(counts,key=lambda t:(-counts[t],t))[:8]
            for left,right in combinations(sorted(terms),2):
                if q is not None and not ({left,right}&q):
                    continue
                key=(left,right)
                edge=edges.setdefault(key,{"left":left,"right":right,"relation":"cooccurs_in_passage","passage_count":0,"documents":set(),"evidence":[]})
                edge["passage_count"]+=1
                edge["documents"].add(doi)
                if len(edge["evidence"])<3:
                    edge["evidence"].append(evidence(doi,checksum,start,end,text))
    selected=sorted(edges.values(),key=lambda e:(-len(e["documents"]),-e["passage_count"],e["left"],e["right"]))[:limit]
    nodes=Counter()
    result=[]
    for edge in selected:
        nodes[edge["left"]]+=1
        nodes[edge["right"]]+=1
        result.append({**edge,"document_count":len(edge["documents"]),"documents":sorted(edge["documents"]),"scientific_claim_verified":False})
    return {"nodes":[{"id":term,"degree":degree} for term,degree in sorted(nodes.items(),key=lambda x:(-x[1],x[0]))],"edges":result,"method":METHOD,"truncated":len(edges)>limit,"causality_verified":False,"scientific_claim_verified":False}

def conflict_candidates(records,limit=20):
    if type(limit) is not int or not 1<=limit<=40:
        raise ValueError("Invalid conflict bounds")
    groups=defaultdict(list)
    for doi,(data,checksum) in sorted(records.items()):
        for i,m in enumerate(QUANTITY.finditer(data["text"])):
            if i>=40:
                break
            label=" ".join(m[1].casefold().split())
            value=Fraction(m[2])
            groups[(label,m[3])].append((doi,value,evidence(doi,checksum,*m.span(),m[0])))
    results=[]
    for (label,unit),items in sorted(groups.items()):
        # First differing pair across distinct documents, never all-pairs explosion.
        first=items[0]
        second=next((x for x in items if x[0]!=first[0] and x[1]!=first[1]),None)
        if second is None:
            alternative=next((x for x in items if x[1]!=first[1]),None)
            if alternative is not None:
                other=next((x for x in items if x[0]!=alternative[0] and x[1]!=alternative[1]),None)
                if other is not None:
                    first,second=alternative,other
        if second is None:
            continue
        results.append({"label":label,"unit":unit,"left_value":str(first[1]),"right_value":str(second[1]),"left":first[2],"right":second[2],"status":"requires_context_review","reason":"same_label_and_unit_different_numeric_values","contradiction_verified":False,"scientific_claim_verified":False})
        if len(results)>=limit:
            break
    return {"candidates":results,"method":"explicit_numeric_difference_v1","scientific_claim_verified":False}
