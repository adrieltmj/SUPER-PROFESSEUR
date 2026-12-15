"""Operator-approved, bounded metadata acquisition. Never send private documents."""
import argparse
import json
from pathlib import Path
from .prometheus_federation import PROVIDERS,acquire
from .prometheus import PROVIDERS as DOI_PROVIDERS, LiteratureIndex,tokens
from .prometheus_native import NativeIndex
from .science import Publication,digest
from .crossref import AcquisitionError

def prepare(topic,queries,providers,rows=5):
    if not isinstance(topic,str) or not topic.strip() or len(topic)>200:
        raise ValueError("Public topic required")
    if not isinstance(queries,list) or not 1<=len(queries)<=3 or any(not isinstance(q,str) or not q.strip() or len(q)>200 for q in queries):
        raise ValueError("Expected 1–3 public search queries")
    queries=[" ".join(q.split()) for q in queries]
    if len(set(q.casefold() for q in queries))!=len(queries):
        raise ValueError("Duplicate search query")
    if not isinstance(providers,list) or not 1<=len(providers)<=3 or any(not isinstance(p,str) or p not in PROVIDERS for p in providers) or len(set(providers))!=len(providers):
        raise ValueError("Invalid provider list")
    if type(rows) is not int or not 1<=rows<=10 or len(queries)*len(providers)>6:
        raise ValueError("At most six acquisition attempts and ten results per attempt")
    calls=[{"provider":p,"query":q,"rows":rows} for q in queries for p in providers]
    data={"version":"public-research-plan-v1","topic":topic.strip(),"queries":queries,"providers":providers,"rows":rows,
          "calls":calls,"maximum_connector_attempts":len(calls),"maximum_http_requests":sum(2 if c["provider"]=="pubmed" else 1 for c in calls),
          "private_documents_used":False,"network_used":False,"metadata_only":True}
    return data|{"plan_sha256":digest(data)}

def run(index,native_index,proposal,*,allow_network=False,public_topics_confirmed=False,acquirer=acquire):
    if allow_network is not True or public_topics_confirmed is not True:
        raise ValueError("Explicit network authorization and public-topic confirmation required")
    if not isinstance(proposal,dict) or proposal!=prepare(proposal.get("topic"),proposal.get("queries"),proposal.get("providers"),proposal.get("rows")):
        raise ValueError("Plan identity mismatch")
    runs=[]
    for call in proposal["calls"]:
        p,q,n=call["provider"],call["query"],call["rows"]
        try:
            raw=acquirer(p,q,n)
            if not isinstance(raw,list) or len(raw)>n:raise ValueError("Invalid provider batch")
            if p in DOI_PROVIDERS:
                if any(not isinstance(r,Publication) for r in raw):raise ValueError("Invalid DOI metadata")
                count=index.ingest(p,raw)
            else:
                if any(not isinstance(r,dict) or r.get("provider")!=p for r in raw):raise ValueError("Native provider mismatch")
                count=native_index.ingest(raw)
            runs.append(call|{"status":"success","stored":count})
        except (AcquisitionError,ValueError,TypeError,KeyError,OSError):
            runs.append(call|{"status":"failed","stored":0})
    data={"plan_sha256":proposal["plan_sha256"],"runs":runs,"attempts":len(runs),
          "metadata_only":True,"full_text_acquired":False,"scientific_claim_verified":False,
          "eligible_for_training":False,"daily_budget_enforced":False,"background_daemon_started":False}
    return data|{"report_sha256":digest(data)}

def metadata_review(index,query,limit=10):
    records=index.search(query,limit);result=[]
    for r in records:
        sources=r["sources"]
        years=sorted({s["year"] for s in sources if s.get("year") is not None})
        titles={tuple(sorted(tokens(s["title"]))) for s in sources}
        result.append({"doi":r["doi"],"sources":sources,"provider_count":len(sources),"reported_years":years,
                       "year_disagreement":len(years)>1,"title_token_disagreement":len(titles)>1,
                       "independent_publications":1,"metadata_disagreement_is_scientific_conflict":False})
    return {"results":result,"scientific_claim_verified":False,"scope":"same_doi_metadata_comparison"}

def main():
    from .config import Settings
    from .storage import Store
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    plan=sub.add_parser("prepare");plan.add_argument("topic");plan.add_argument("--query",action="append",required=True);plan.add_argument("--provider",action="append",required=True);plan.add_argument("--rows",type=int,default=5);plan.add_argument("--output",type=Path,required=True)
    execute=sub.add_parser("run");execute.add_argument("plan",type=Path);execute.add_argument("--allow-network",action="store_true");execute.add_argument("--public-topics-confirmed",action="store_true")
    args=p.parse_args()
    if args.command=="prepare":
        r=prepare(args.topic,args.query,args.provider,args.rows)
        with args.output.open("x",encoding="utf-8") as f:json.dump(r,f,ensure_ascii=False,indent=2)
    else:
        if not args.allow_network or not args.public_topics_confirmed:p.error("Explicit authorization required")
        with args.plan.open("rb") as f:raw=f.read(32769)
        if len(raw)>32768:p.error("Plan too large")
        store=Store(Settings.from_env().database);store.initialize()
        index=LiteratureIndex(store);native=NativeIndex(store);index.initialize();native.initialize()
        r=run(index,native,json.loads(raw),allow_network=True,public_topics_confirmed=True)
    print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
