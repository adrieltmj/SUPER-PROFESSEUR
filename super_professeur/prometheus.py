"""PROMETHEUS V2: operator-controlled DOI metadata and portable lexical index."""
from contextlib import nullcontext
import argparse
import json
import re
import unicodedata
import time
from urllib.parse import urlencode
from .crossref import acquire as crossref_acquire, fetch, AcquisitionError
from .science import Publication, canonical, digest

PROVIDERS = ("crossref", "europepmc", "datacite", "openalex", "zenodo")
ENDPOINTS = {
    "europepmc": "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
    "datacite": "https://api.datacite.org/dois",
    "openalex": "https://api.openalex.org/works",
    "zenodo": "https://zenodo.org/api/records",
}
CAPACITY = 10000

def tokens(text):
    normalized = unicodedata.normalize("NFKD", text.casefold())
    normalized = "".join(c for c in normalized if not unicodedata.combining(c))
    return set(re.findall(r"[^\W_]+", normalized, re.UNICODE))

def acquire(provider, query, rows=10, *, transport=fetch):
    if provider not in PROVIDERS or not isinstance(query, str) or not query.strip() or len(query)>300 or type(rows) is not int or not 1<=rows<=20:
        raise ValueError("Invalid provider or acquisition bounds")
    if provider == "crossref":
        return crossref_acquire(query, rows, transport=transport)
    if provider == "europepmc":
        params = {"query":query,"format":"json","resultType":"lite","pageSize":rows}
    elif provider=="datacite":
        params = {"query":query,"page[size]":rows,"fields[dois]":"doi,titles,publicationYear,types"}
    elif provider=="openalex":
        params={"search":query,"per_page":rows,"select":"doi,display_name,publication_year,type"}
    else:
        params={"q":query,"size":rows}
    data = transport(ENDPOINTS[provider]+"?"+urlencode(params))
    if not isinstance(data,dict):
        raise AcquisitionError("Invalid metadata envelope")
    if provider=="europepmc":
        group=data.get("resultList")
        items=group.get("result") if isinstance(group,dict) else None
    elif provider=="datacite":
        items=data.get("data")
    elif provider=="openalex":
        items=data.get("results")
    else:
        group=data.get("hits")
        items=group.get("hits") if isinstance(group,dict) else None
    if not isinstance(items,list) or len(items)>rows:
        raise AcquisitionError("Invalid metadata item count")
    records={}
    for item in items:
        try:
            if provider=="europepmc":
                raw=item.get("pubYear")
                year=int(raw) if isinstance(raw,str) and re.fullmatch(r"[0-9]{4}",raw) else raw
                pub=Publication(item["doi"].strip().lower(),item["title"].strip(),year,"article")
            elif provider=="openalex":
                doi=item["doi"].strip().lower().removeprefix("https://doi.org/")
                pub=Publication(doi,item["display_name"].strip(),item.get("publication_year"),item.get("type","unknown"))
            elif provider=="zenodo":
                attr=item["metadata"]
                date=attr.get("publication_date","")
                year=int(date[:4]) if isinstance(date,str) and re.fullmatch(r"[0-9]{4}",date[:4]) else None
                kind=attr.get("resource_type",{}).get("type","unknown")
                pub=Publication((item.get("doi") or attr["doi"]).strip().lower(),attr["title"].strip(),year,kind)
            else:
                attr=item["attributes"]
                pub=Publication(attr["doi"].strip().lower(),attr["titles"][0]["title"].strip(),attr.get("publicationYear"),attr.get("types",{}).get("resourceTypeGeneral","unknown"))
        except (AttributeError,KeyError,IndexError,TypeError,ValueError):
            continue
        records.setdefault(pub.doi,pub)
    return list(records.values())

class LiteratureIndex:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock

    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS literature_v2 (doi TEXT NOT NULL, provider TEXT NOT NULL, payload TEXT NOT NULL, sha256 TEXT NOT NULL, updated_at INTEGER NOT NULL, PRIMARY KEY(doi,provider))")
            db.execute("CREATE TABLE IF NOT EXISTS literature_tokens_v2 (term TEXT NOT NULL, doi TEXT NOT NULL, provider TEXT NOT NULL, PRIMARY KEY(term,doi,provider), FOREIGN KEY(doi,provider) REFERENCES literature_v2(doi,provider) ON DELETE CASCADE)")
            db.execute("CREATE INDEX IF NOT EXISTS literature_tokens_document_v2 ON literature_tokens_v2(doi,provider)")

    def ingest(self,provider,publications, *, transaction=None):
        if provider not in PROVIDERS or len(publications)>20:
            raise ValueError("Invalid provider or batch")
        with (self.store.connect() if transaction is None else nullcontext(transaction)) as db:
            if transaction is None:
                db.execute("BEGIN IMMEDIATE")
            for pub in publications:
                if not isinstance(pub,Publication):
                    raise ValueError("Invalid publication")
                record={**pub.record(),"provider":provider}
                exists=db.execute("SELECT 1 FROM literature_v2 WHERE doi=? AND provider=?",(pub.doi,provider)).fetchone()
                if not exists and db.execute("SELECT count(*) FROM literature_v2").fetchone()[0]>=CAPACITY:
                    raise ValueError("Literature index capacity reached")
                db.execute("INSERT INTO literature_v2 VALUES(?,?,?,?,?) ON CONFLICT(doi,provider) DO UPDATE SET payload=excluded.payload,sha256=excluded.sha256,updated_at=excluded.updated_at",(pub.doi,provider,canonical(record),digest(record),int(self.clock())))
                db.execute("DELETE FROM literature_tokens_v2 WHERE doi=? AND provider=?",(pub.doi,provider))
                db.executemany("INSERT INTO literature_tokens_v2 VALUES(?,?,?)",[(term,pub.doi,provider) for term in tokens(pub.title)])
        return len({pub.doi for pub in publications})

    def search(self,query,limit=10,provider=None):
        if not isinstance(query,str) or not 1<=len(query)<=300 or type(limit) is not int or not 1<=limit<=20 or (provider is not None and provider not in PROVIDERS):
            raise ValueError("Invalid search bounds")
        terms=sorted(tokens(query))
        if not terms:
            return []
        placeholders=",".join("?" for _ in terms)
        predicate=" AND provider=?" if provider else ""
        params=terms+([provider] if provider else [])+[limit]
        with self.store.connect() as db:
            db.execute("BEGIN")
            matches=db.execute("SELECT doi,count(DISTINCT term) AS score FROM literature_tokens_v2 WHERE term IN ("+placeholders+")"+predicate+" GROUP BY doi ORDER BY score DESC,doi LIMIT ?",params).fetchall()
            output=[]
            for match in matches:
                rows=db.execute("SELECT provider,payload,sha256,updated_at FROM literature_v2 WHERE doi=?"+predicate+" ORDER BY provider",[match["doi"]]+([provider] if provider else [])).fetchall()
                sources=[]
                for row in rows:
                    record=json.loads(row["payload"])
                    if digest(record)!=row["sha256"] or record["doi"]!=match["doi"] or record["provider"]!=row["provider"]:
                        raise RuntimeError("Literature integrity mismatch")
                    sources.append({**record,"sha256":row["sha256"],"updated_at":row["updated_at"]})
                output.append({"doi":match["doi"],"score":match["score"],"sources":sources,"scientific_claim_verified":False})
            return output

def main():
    from .config import Settings
    from .storage import Store
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--provider",choices=PROVIDERS,default="crossref")
    parser.add_argument("--rows",type=int,default=10)
    parser.add_argument("--allow-network",action="store_true")
    args=parser.parse_args()
    if not args.allow_network:
        parser.error("Explicit network authorization required; public research topics only.")
    try:
        records=acquire(args.provider,args.query,args.rows)
        store=Store(Settings.from_env().database)
        store.initialize()
        index=LiteratureIndex(store)
        index.initialize()
        count=index.ingest(args.provider,records)
    except (ValueError,AcquisitionError) as exc:
        parser.exit(1,str(exc)+"\n")
    print(json.dumps({"stored":count,"provider":args.provider,"status":"metadata_only","scientific_claim_verified":False}))

if __name__=="__main__":
    main()
