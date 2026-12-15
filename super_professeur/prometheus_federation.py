"""Bounded federation of existing public scientific metadata connectors."""
from collections import Counter
from . import prometheus as doi
from . import prometheus_native as native
from .prometheus_vectors import features
from .crossref import AcquisitionError
from .science import Publication,digest

PROVIDERS=doi.PROVIDERS+native.PROVIDERS

def acquire(provider,query,rows):
    return (doi.acquire if provider in doi.PROVIDERS else native.acquire)(provider,query,rows)

def search(index,native_index,query,limit=10):
    if not isinstance(query,str) or not 1<=len(query)<=300 or type(limit) is not int or not 1<=limit<=20:
        raise ValueError("Invalid search")
    result=[{"id":"doi:"+r["doi"],"score":r["score"],"sources":r["sources"]} for r in index.search(query,limit)]
    result.extend({"id":r["provider"]+":"+r["identifier"],"score":r["score"],"sources":[r]} for r in native_index.search(query,limit))
    return {"results":sorted(result,key=lambda r:(-r["score"],r["id"]))[:limit],
            "method":"federated_lexical_metadata","cross_identifier_deduplication":False,
            "scientific_claim_verified":False,"network_used":False}

def discover(index,native_index,query,providers,rows=5,*,allow_network=False,acquirer=acquire):
    if allow_network is not True:raise ValueError("Explicit public-topic authorization required")
    if not isinstance(query,str) or not query.strip() or len(query)>200 or not isinstance(providers,list) or not 1<=len(providers)<=3 or any(not isinstance(p,str) or p not in PROVIDERS for p in providers) or len(set(providers))!=len(providers) or type(rows) is not int or not 1<=rows<=10:
        raise ValueError("Invalid discovery bounds")
    runs=[];titles=[]
    def fetch_one(provider,q):
        try:
            raw=acquirer(provider,q,rows)
            if not isinstance(raw,list) or len(raw)>rows:raise ValueError("Invalid acquisition batch")
            if provider in doi.PROVIDERS:
                if any(not isinstance(p,Publication) for p in raw):raise ValueError("Invalid DOI record")
                count=index.ingest(provider,raw);names=[p.title for p in raw]
            else:
                if any(not isinstance(p,dict) or p.get("provider")!=provider for p in raw):raise ValueError("Provider mismatch")
                count=native_index.ingest(raw);names=[p["title"] for p in raw]
            titles.extend(names)
            runs.append({"provider":provider,"query":q,"stored":count,"status":"success"})
        except (AcquisitionError,ValueError,TypeError,KeyError,OSError) as exc:
            runs.append({"provider":provider,"query":q,"stored":0,"status":"failed","error_type":type(exc).__name__})
    for provider in providers:fetch_one(provider,query.strip())
    terms=Counter()
    for t in titles:terms.update(set(features(t)))
    known=set(features(query))
    candidates=sorted((t for t,n in terms.items() if t not in known and n>=2 and t.isalpha() and 4<=len(t)<=30),key=lambda t:(-terms[t],t))
    succeeded=[r["provider"] for r in runs if r["status"]=="success"]
    if candidates and succeeded:fetch_one(succeeded[0],query.strip()+" "+candidates[0])
    result={"runs":runs,"local_results":search(index,native_index,query,20)["results"],
            "acquisition_attempts":len(runs),"maximum_http_requests":8,
            "scope":"operator_authorized_public_metadata","scientific_claim_verified":False,"eligible_for_training":False}
    return result|{"report_sha256":digest(result)}
