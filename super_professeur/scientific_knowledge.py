"""Literature metadata ingestion; no automatic training or factual certification."""
import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def _fetch(url):
    request=urllib.request.Request(url,headers={"User-Agent":"SuperProfesseurResearch/1.0"})
    with urllib.request.build_opener(_NoRedirect()).open(request,timeout=15) as response:
        data=response.read(2_000_001)
    if len(data)>2_000_000:
        raise ValueError("response exceeds limit")
    return data

def _query(query,limit,allow_network):
    if allow_network is not True:
        raise PermissionError("network permission required")
    if not isinstance(query,str) or not 1<=len(query.strip())<=200 or type(limit) is not int or not 1<=limit<=20:
        raise ValueError("invalid query or limit")

def parse_openalex(raw):
    rows=json.loads(raw)["results"]
    if not isinstance(rows,list) or len(rows)>20:
        raise ValueError("invalid result count")
    return [{"source":"openalex","id":r["id"],"title":r.get("display_name") or "",
        "doi":r.get("doi"),"year":r.get("publication_year"),
        "references":(r.get("referenced_works") or [])[:100],
        "license_metadata":(r.get("primary_location") or {}).get("license"),
        "review_status":"unverified"} for r in rows]

def search_openalex(query,limit=10,*,allow_network=False):
    _query(query,limit,allow_network)
    key=os.environ.get("OPENALEX_API_KEY")
    if not key:
        raise RuntimeError("OPENALEX_API_KEY must be configured by operator")
    params=urllib.parse.urlencode({"search":query,"per_page":limit,"api_key":key,
        "select":"id,display_name,doi,publication_year,referenced_works,primary_location"})
    try:
        raw=_fetch("https://api.openalex.org/works?"+params)
    except Exception:
        raise RuntimeError("OpenAlex request failed") from None
    return parse_openalex(raw)

def parse_arxiv(raw):
    if len(raw)>2_000_000 or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("unsafe XML")
    root=ET.fromstring(raw)
    ns={"a":"http://www.w3.org/2005/Atom"}
    entries=root.findall("a:entry",ns)
    if len(entries)>20:
        raise ValueError("too many entries")
    return [{"source":"arxiv","id":e.findtext("a:id",default="",namespaces=ns),
        "title":" ".join(e.findtext("a:title",default="",namespaces=ns).split()),
        "year":e.findtext("a:published",default="",namespaces=ns)[:4],
        "references":[],"license_metadata":None,"review_status":"unverified_preprint"}
        for e in entries]

def search_arxiv(query,limit=10,*,allow_network=False):
    _query(query,limit,allow_network)
    params=urllib.parse.urlencode({"search_query":"all:"+query,"start":0,"max_results":limit})
    return parse_arxiv(_fetch("https://export.arxiv.org/api/query?"+params))

def knowledge_map(records):
    if not isinstance(records,list) or not 1<=len(records)<=100:
        raise ValueError("invalid records")
    ids=set()
    edges=set()
    for r in records:
        ident=r["id"]
        if not isinstance(ident,str) or not 1<=len(ident)<=300 or ident in ids:
            raise ValueError("invalid or duplicate identifier")
        ids.add(ident)
        refs=r.get("references",[])
        if not isinstance(refs,list) or len(refs)>100:
            raise ValueError("invalid references")
        for ref in refs:
            if not isinstance(ref,str) or not 1<=len(ref)<=300:
                raise ValueError("invalid reference")
            edges.add((ident,ref))
    return {"nodes":sorted(ids),"internal_edges":[list(e) for e in sorted(edges) if e[1] in ids],
        "external_reference_count":sum(e[1] not in ids for e in edges),"claims_validated":False}

def stage_knowledge(record,claim,evidence,rights_reference):
    if not isinstance(record,dict) or record.get("source") not in ("openalex","arxiv","crossref") or not isinstance(record.get("id"),str) or not record["id"]:
        raise ValueError("invalid provenance")
    for value in (claim,evidence,rights_reference):
        if not isinstance(value,str) or not 1<=len(value.strip())<=4000:
            raise ValueError("invalid evidence or rights declaration")
    item={"source":record["source"],"source_id":record["id"],"claim":claim,
        "evidence":evidence,"rights_reference":rights_reference}
    return {"candidate":item,"sha256":hashlib.sha256(json.dumps(item,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
        "status":"quarantined_pending_review","rights_verified":False,"training_authorized":False,"claim_verified":False}
