"""Extractive sections and explicit DOI mentions in private documents."""
import re
from .science import Publication,digest
from .prometheus_documents import passages

HEADINGS={"abstract":"abstract","résumé":"abstract","introduction":"introduction",
          "methods":"methods","methodology":"methods","materials and methods":"methods","méthodes":"methods",
          "results":"results","résultats":"results","discussion":"discussion","limitations":"limitations",
          "limites":"limitations","conclusion":"conclusion","references":"references","références":"references"}
DOI=re.compile(r"(?i)\b10\.[0-9]{4,9}/[-._;()/:A-Z0-9]{1,300}")

def evidence(record,checksum,start,end):
    return {"doi":record["doi"],"document_sha256":checksum,"source":record["source"],
            "license":record["license"],"attribution":record["attribution"],
            "start":start,"end":end,"excerpt":record["text"][start:end]}

def sections(documents,owner,doi):
    records=documents._verified_records(owner)
    if doi not in records:raise LookupError("Document unavailable")
    r,h=records[doi];text=r["text"];head=[]
    for m in re.finditer(r"(?m)^[^\n]{1,80}$",text):
        line=re.sub(r"^\s*\d+(?:\.\d+)*[.)]?\s+","",m[0]).strip().rstrip(":").casefold()
        if line in HEADINGS:head.append((m.start(),m.end(),HEADINGS[line]))
        if len(head)>=40:break
    result=[]
    for i,(start,end,kind) in enumerate(head):
        stop=head[i+1][0] if i+1<len(head) else len(text)
        for a,b,_ in passages(text[end:stop]):
            if len(result)>=30:break
            result.append({"section":kind,"heading":text[start:end],**evidence(r,h,end+a,end+b)})
        if len(result)>=30:break
    data={"doi":doi,"document_sha256":h,"sections":result,"headings_detected":len(head),
          "method":"explicit_heading_extraction","coverage_complete":False,"scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}

def citations(documents,owner,limit=60):
    if type(limit) is not int or not 1<=limit<=100:raise ValueError("Invalid citation limit")
    records=documents._verified_records(owner);edges=[];nodes={};seen=set();truncated=False
    for doi,(r,h) in sorted(records.items()):
        for m in DOI.finditer(r["text"]):
            target=m[0].rstrip(".,;:").lower()
            try:Publication(target,"DOI candidate")
            except ValueError:continue
            if target==doi or (doi,target) in seen:continue
            seen.add((doi,target))
            if len(edges)>=limit:truncated=True;break
            for ident in (doi,target):
                if ident in records:
                    d,sha=records[ident];nodes[ident]={"id":ident,"kind":"local_document","title":d["title"],"sha256":sha}
                else:nodes[ident]={"id":ident,"kind":"unresolved_doi_mention"}
            edges.append({"from":doi,"to":target,"relation":"mentions_doi_candidate",
                          "evidence":evidence(r,h,m.start(),m.start()+len(target)),
                          "citation_verified":False,"supports_claim":False})
        if truncated:break
    data={"nodes":[nodes[k] for k in sorted(nodes)],"edges":edges,"truncated":truncated,
          "scope":"private_document_doi_mentions","scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}
