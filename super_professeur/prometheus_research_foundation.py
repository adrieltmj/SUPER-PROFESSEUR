"""Bounded research foundation. Metadata is not proof of scientific validity.
Network access is explicit and restricted to the Crossref works endpoint.
"""
import json
import re
import hashlib
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler
from collections import Counter

MAX_BYTES=2_000_000
DOI=re.compile(r"10\.\d{4,9}/\S+",re.I)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def search_publications(query,*,limit=20,allow_network=False):
    if allow_network is not True:
        raise PermissionError("explicit network approval required")
    if not isinstance(query,str) or not 1<=len(query.strip())<=300:
        raise ValueError("invalid search query")
    if type(limit) is not int or not 1<=limit<=50:
        raise ValueError("invalid result limit")
    url="https://api.crossref.org/works?"+urlencode({"query":query,"rows":limit,
        "select":"DOI,title,type,issued,publisher,license"})
    req=Request(url,headers={"Accept":"application/json","User-Agent":"SuperProfesseurResearch/0.1"})
    with build_opener(NoRedirect()).open(req,timeout=15) as response:
        raw=response.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("response exceeds budget")
    obj=json.loads(raw)
    return normalize_publications(obj["message"]["items"],limit=limit)

def normalize_publications(items,*,limit=50):
    if type(limit) is not int or not 1<=limit<=50:
        raise ValueError("invalid limit")
    if not isinstance(items,list) or len(items)>limit:
        raise ValueError("invalid publication count")
    results=[]
    seen=set()
    for item in items:
        doi=item.get("DOI","")
        titles=item.get("title",[])
        if not isinstance(doi,str) or len(doi)>300 or not DOI.fullmatch(doi):
            continue
        doi=doi.lower()
        if doi in seen or not isinstance(titles,list) or not titles or not isinstance(titles[0],str):
            continue
        title=titles[0].strip()
        if not title or len(title)>2000:
            continue
        seen.add(doi)
        licenses=item.get("license",[])
        urls=[x["URL"][:1000] for x in licenses[:10] if isinstance(x,dict) and isinstance(x.get("URL"),str)] if isinstance(licenses,list) else []
        year=None
        try:
            candidate=item["issued"]["date-parts"][0][0]
            if type(candidate) is int and 1000<=candidate<=2100:
                year=candidate
        except (KeyError,IndexError,TypeError):
            pass
        results.append({"doi":doi,"title":title,"year":year,
            "license_metadata":urls,"fulltext_acquired":False,
            "training_rights_verified":False,"scientific_claim_verified":False})
    return results

def compare_evidence(claims):
    """Compare operator-supplied coded findings, not inferred paper conclusions."""
    if not isinstance(claims,list) or not 1<=len(claims)<=200:
        raise ValueError("invalid evidence count")
    seen=set()
    counts=Counter()
    for row in claims:
        doi=row["doi"]
        stance=row["stance"]
        if not isinstance(doi,str) or not DOI.fullmatch(doi) or doi.lower() in seen:
            raise ValueError("invalid or duplicate DOI")
        if stance not in {"supports","contradicts","inconclusive"}:
            raise ValueError("invalid stance")
        if not isinstance(row.get("excerpt"),str) or not 1<=len(row["excerpt"].strip())<=1000:
            raise ValueError("evidence excerpt required")
        seen.add(doi.lower())
        counts[stance]+=1
    return {"counts":dict(counts),"conflict_detected":bool(counts["supports"] and counts["contradicts"]),
        "independent_studies_verified":False,"claim_verified":False}

def research_plan(question,publications,evidence=None):
    if not isinstance(question,str) or not 1<=len(question.strip())<=1000:
        raise ValueError("invalid research question")
    if not isinstance(publications,list) or len(publications)>50:
        raise ValueError("invalid publications")
    dois=[]
    for row in publications:
        doi=row["doi"]
        if not isinstance(doi,str) or not DOI.fullmatch(doi):
            raise ValueError("invalid source")
        dois.append(doi.lower())
    if len(set(dois))!=len(dois):
        raise ValueError("duplicate sources")
    comparison=compare_evidence(evidence) if evidence else None
    if evidence and not {r["doi"].lower() for r in evidence}<=set(dois):
        raise ValueError("evidence outside source collection")
    gaps=[]
    if not dois:
        gaps.append("no_publications_supplied")
    if not comparison:
        gaps.append("no_coded_evidence")
    elif comparison["conflict_detected"]:
        gaps.append("conflicting_findings_require_review")
    gaps.append("independent_replication_not_established")
    result={"question":question,"sources":sorted(dois),"evidence":comparison,
        "review_gaps":gaps,"steps":["Verify publication identity and access rights",
        "Review methods and extract findings","Assess study quality and conflicting results",
        "Specify a falsifiable hypothesis and evaluation protocol",
        "Seek independent reproduction and document uncertainty"],
        "status":"draft_research_plan","scientific_novelty_verified":False,
        "automatic_experiment_authorized":False,"training_authorized":False}
    raw=json.dumps(result,sort_keys=True,ensure_ascii=False,separators=(",",":"))
    return {**result,"sha256":hashlib.sha256(raw.encode()).hexdigest()}
