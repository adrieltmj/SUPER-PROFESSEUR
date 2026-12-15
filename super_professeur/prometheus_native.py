"""Bounded native identifiers for arXiv and PubMed; no DOI required."""
from contextlib import nullcontext
import argparse
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import urlencode
from .crossref import fetch, NoRedirect, MAX_BYTES, AcquisitionError
from .science import canonical,digest
from .prometheus import tokens

ARXIV="https://export.arxiv.org/api/query"
NCBI="https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
NS={"a":"http://www.w3.org/2005/Atom"}
PROVIDERS=("arxiv","pubmed")
PATTERNS={"arxiv":r"(?:[0-9]{4}\.[0-9]{4,5}|[a-zA-Z][a-zA-Z0-9.-]*/[0-9]{7})(?:v[1-9][0-9]{0,4})?","pubmed":r"[1-9][0-9]{0,9}"}

def record(provider,ident,title,year=None):
    if provider not in PROVIDERS or not isinstance(ident,str) or not re.fullmatch(PATTERNS[provider],ident):
        raise ValueError("Invalid native identifier")
    if not isinstance(title,str) or not title.strip() or len(title)>500:
        raise ValueError("Invalid title")
    if year is not None and (type(year) is not int or not 1000<=year<=2200):
        raise ValueError("Invalid year")
    source=("https://arxiv.org/abs/" if provider=="arxiv" else "https://pubmed.ncbi.nlm.nih.gov/")+ident
    return {"provider":provider,"identifier":ident,"title":title.strip(),"year":year,"source":source,"status":"metadata_only","scientific_claim_verified":False}

def year_from(value):
    if isinstance(value,str) and re.match(r"[0-9]{4}",value):
        return int(value[:4])
    return None

def atom_fetch(url):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request(url,headers={"Accept":"application/atom+xml","User-Agent":"SuperProfesseur educational metadata"})
    try:
        with opener.open(req,timeout=15) as response:
            data=response.read(MAX_BYTES+1)
    except OSError as exc:
        raise AcquisitionError("arXiv unavailable") from exc
    return data

def acquire(provider,query,rows=10,*,json_transport=fetch,xml_transport=atom_fetch):
    if provider not in PROVIDERS or not isinstance(query,str) or not query.strip() or len(query)>300 or type(rows) is not int or not 1<=rows<=20:
        raise ValueError("Invalid provider or search bounds")
    out={}
    if provider=="arxiv":
        raw=xml_transport(ARXIV+"?"+urlencode({"search_query":"all:"+query,"start":0,"max_results":rows}))
        if not isinstance(raw,bytes) or len(raw)>MAX_BYTES:
            raise AcquisitionError("Invalid Atom size")
        # Restrict encoding to UTF-8 so DTD detection cannot be bypassed with UTF-16.
        try:
            decoded=raw.decode("utf-8-sig")
            if "\x00" in decoded or re.search(r"<!\s*(?:DOCTYPE|ENTITY)",decoded,re.I):
                raise AcquisitionError("DTD and entities prohibited")
            root=ET.fromstring(decoded)
        except (UnicodeError,ET.ParseError) as exc:
            raise AcquisitionError("Malformed Atom response") from exc
        if root.tag!="{http://www.w3.org/2005/Atom}feed":
            raise AcquisitionError("Invalid Atom feed")
        entries=root.findall("a:entry",NS)
        if len(entries)>rows:
            raise AcquisitionError("Too many entries")
        for item in entries:
            try:
                ident=item.findtext("a:id","",NS)
                match=re.fullmatch(r"https?://arxiv\.org/abs/(.+)",ident)
                if not match:
                    continue
                r=record(provider,match[1]," ".join(item.findtext("a:title","",NS).split()),year_from(item.findtext("a:published","",NS)))
                out[r["identifier"]]=r
            except ValueError:
                continue
    else:
        data=json_transport(NCBI+"esearch.fcgi?"+urlencode({"db":"pubmed","term":query,"retmode":"json","retmax":rows,"tool":"super_professeur"}))
        group=data.get("esearchresult") if isinstance(data,dict) else None
        ids=group.get("idlist") if isinstance(group,dict) else None
        if not isinstance(ids,list) or len(ids)>rows or any(not isinstance(i,str) or not re.fullmatch(PATTERNS["pubmed"],i) for i in ids):
            raise AcquisitionError("Invalid PubMed identifiers")
        if not ids:
            return []
        data=json_transport(NCBI+"esummary.fcgi?"+urlencode({"db":"pubmed","id":",".join(dict.fromkeys(ids)),"retmode":"json","tool":"super_professeur"}))
        group=data.get("result") if isinstance(data,dict) else None
        if not isinstance(group,dict):
            raise AcquisitionError("Invalid PubMed summary")
        for ident in ids:
            item=group.get(ident)
            if not isinstance(item,dict) or item.get("uid")!=ident:
                continue
            try:
                out[ident]=record(provider,ident,item.get("title"),year_from(item.get("pubdate")))
            except ValueError:
                continue
    return list(out.values())

class NativeIndex:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS research_native (provider TEXT NOT NULL, ident TEXT NOT NULL, payload TEXT NOT NULL, sha256 TEXT NOT NULL, updated_at INTEGER NOT NULL, PRIMARY KEY(provider,ident))")
    def ingest(self,records, *, transaction=None):
        if len(records)>20:
            raise ValueError("Batch too large")
        with (self.store.connect() if transaction is None else nullcontext(transaction)) as db:
            if transaction is None:
                db.execute("BEGIN IMMEDIATE")
            for value in records:
                r=record(value["provider"],value["identifier"],value["title"],value.get("year"))
                key=(r["provider"],r["identifier"])
                exists=db.execute("SELECT 1 FROM research_native WHERE provider=? AND ident=?",key).fetchone()
                if not exists and db.execute("SELECT count(*) FROM research_native").fetchone()[0]>=10000:
                    raise ValueError("Native corpus full")
                db.execute("INSERT INTO research_native VALUES(?,?,?,?,?) ON CONFLICT(provider,ident) DO UPDATE SET payload=excluded.payload,sha256=excluded.sha256,updated_at=excluded.updated_at",(*key,canonical(r),digest(r),int(self.clock())))
        return len({(r["provider"],r["identifier"]) for r in records})
    def search(self,query,limit=10,provider=None):
        if not isinstance(query,str) or not 1<=len(query)<=300 or type(limit) is not int or not 1<=limit<=20 or (provider is not None and provider not in PROVIDERS):
            raise ValueError("Invalid search")
        q=tokens(query)
        if not q:
            return []
        with self.store.connect() as db:
            rows=db.execute("SELECT * FROM research_native"+(" WHERE provider=?" if provider else ""),[provider] if provider else []).fetchall()
        out=[]
        for row in rows:
            r=json.loads(row["payload"])
            if digest(r)!=row["sha256"] or r["provider"]!=row["provider"] or r["identifier"]!=row["ident"]:
                raise RuntimeError("Native metadata integrity mismatch")
            score=len(q & tokens(r["title"]))
            if score:
                out.append({**r,"score":score,"sha256":row["sha256"],"updated_at":row["updated_at"]})
        return sorted(out,key=lambda r:(-r["score"],r["provider"],r["identifier"]))[:limit]

def main():
    from .config import Settings
    from .storage import Store
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("query")
    p.add_argument("--provider",required=True,choices=PROVIDERS)
    p.add_argument("--rows",type=int,default=10)
    p.add_argument("--allow-network",action="store_true")
    a=p.parse_args()
    if not a.allow_network:
        p.error("Explicit network authorization required; public research topics only.")
    try:
        records=acquire(a.provider,a.query,a.rows)
        store=Store(Settings.from_env().database);store.initialize()
        index=NativeIndex(store);index.initialize()
        count=index.ingest(records)
    except (ValueError,AcquisitionError) as exc:
        p.exit(1,str(exc)+"\n")
    print(json.dumps({"stored":count,"status":"metadata_only"}))

if __name__=="__main__":
    main()
