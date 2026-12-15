"""Private local text corpus: rights declaration, provenance and passage retrieval."""
import re
import time
from .science import Publication, digest, canonical
from .prometheus import tokens
import json

LICENSES=("CC0-1.0","CC-BY-4.0","CC-BY-SA-4.0","operator-owned")
MAX_TEXT=20000
MAX_DOCS=100
MAX_PASSAGE=800

def passages(text):
    # Preserve exact offsets into the original text; no inferred scientific facts.
    start=0
    while start<len(text):
        end=min(start+MAX_PASSAGE,len(text))
        if end<len(text):
            split=text.rfind(" ",start+MAX_PASSAGE//2,end)
            if split>start:
                end=split+1
        if text[start:end].strip():
            yield start,end,text[start:end]
        start=end

class Documents:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock

    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS research_docs_v3 (owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, doi TEXT NOT NULL, payload TEXT NOT NULL, checksum TEXT NOT NULL, updated_at INTEGER NOT NULL, PRIMARY KEY(owner,doi))")

    def put(self,owner,doi,title,text,license,attribution,rights_confirmed):
        pub=Publication(doi,title)
        if type(text) is not str or not text.strip() or len(text)>MAX_TEXT or "\x00" in text:
            raise ValueError("Invalid document text")
        if license not in LICENSES or rights_confirmed is not True or not isinstance(attribution,str) or not attribution.strip() or len(attribution)>500:
            raise ValueError("Rights declaration and attribution required")
        record={"doi":doi,"title":title,"text":text,"license":license,"attribution":attribution,"source":pub.record()["source"],"rights_status":"user_declared_not_independently_verified","scientific_claim_verified":False}
        checksum=digest(record)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            exists=db.execute("SELECT 1 FROM research_docs_v3 WHERE owner=? AND doi=?",(owner,doi)).fetchone()
            if not exists and db.execute("SELECT count(*) FROM research_docs_v3 WHERE owner=?",(owner,)).fetchone()[0]>=MAX_DOCS:
                raise ValueError("Private document capacity reached")
            db.execute("INSERT INTO research_docs_v3 VALUES(?,?,?,?,?) ON CONFLICT(owner,doi) DO UPDATE SET payload=excluded.payload,checksum=excluded.checksum,updated_at=excluded.updated_at",(owner,doi,canonical(record),checksum,int(self.clock())))
        return {"doi":doi,"sha256":checksum,"rights_status":record["rights_status"],"scientific_claim_verified":False}

    def search(self,owner,query,limit=10):
        if not isinstance(query,str) or not 1<=len(query)<=300 or type(limit) is not int or not 1<=limit<=20:
            raise ValueError("Invalid search")
        q=tokens(query)
        if not q:
            return []
        with self.store.connect() as db:
            rows=db.execute("SELECT doi,payload,checksum FROM research_docs_v3 WHERE owner=?",(owner,)).fetchall()
        results=[]
        for row in rows:
            record=json.loads(row["payload"])
            if digest(record)!=row["checksum"] or record["doi"]!=row["doi"]:
                raise RuntimeError("Document integrity mismatch")
            for start,end,excerpt in passages(record["text"]):
                match=q & tokens(excerpt)
                if not match:
                    continue
                results.append({"doi":record["doi"],"title":record["title"],"source":record["source"],"license":record["license"],"attribution":record["attribution"],"start":start,"end":end,"excerpt":excerpt,"score":len(match),"document_sha256":row["checksum"],"rights_status":record["rights_status"],"scientific_claim_verified":False})
        return sorted(results,key=lambda r:(-r["score"],r["doi"],r["start"]))[:limit]

    def _verified_records(self,owner,identifiers=None):
        with self.store.connect() as db:
            if identifiers is None:
                rows=db.execute("SELECT doi,payload,checksum FROM research_docs_v3 WHERE owner=?",(owner,)).fetchall()
            else:
                rows=db.execute("SELECT doi,payload,checksum FROM research_docs_v3 WHERE owner=? AND doi IN (?,?)",(owner,*identifiers)).fetchall()
        result={}
        for row in rows:
            data=json.loads(row["payload"])
            if digest(data)!=row["checksum"] or data["doi"]!=row["doi"]:
                raise RuntimeError("Document integrity mismatch")
            result[row["doi"]]=(data,row["checksum"])
        return result

    def vector_search(self,owner,query,limit=10):
        from .prometheus_vectors import rank
        if not isinstance(query,str) or not 1<=len(query)<=300 or type(limit) is not int or not 1<=limit<=20:
            raise ValueError("Invalid vector search")
        items=[]
        for record,checksum in self._verified_records(owner).values():
            for start,end,excerpt in passages(record["text"]):
                items.append({"doi":record["doi"],"title":record["title"],"source":record["source"],"license":record["license"],"attribution":record["attribution"],"start":start,"end":end,"excerpt":excerpt,"document_sha256":checksum,"rights_status":record["rights_status"],"scientific_claim_verified":False})
        return rank(query,items,limit)

    def compare(self,owner,left,right):
        from .prometheus_vectors import compare
        if left==right:
            raise ValueError("Two distinct documents required")
        records=self._verified_records(owner,(left,right))
        if left not in records or right not in records:
            raise LookupError("Document unavailable")
        a,ash=records[left]
        b,bsh=records[right]
        return {**compare(a["text"],b["text"]),"left":{"doi":left,"sha256":ash},"right":{"doi":right,"sha256":bsh}}

    def graph(self,owner,query=None,limit=30):
        from .prometheus_graph import graph
        return graph(self._verified_records(owner),passages,query,limit)

    def conflicts(self,owner,limit=20):
        from .prometheus_graph import conflict_candidates
        return conflict_candidates(self._verified_records(owner),limit)

    def analyze(self,owner,doi):
        from .prometheus_extract import extract
        with self.store.connect() as db:
            row=db.execute("SELECT payload,checksum FROM research_docs_v3 WHERE owner=? AND doi=?",(owner,doi)).fetchone()
        if row is None:
            raise LookupError("Document unavailable")
        record=json.loads(row["payload"])
        if digest(record)!=row["checksum"] or record["doi"]!=doi:
            raise RuntimeError("Document integrity mismatch")
        return {**extract(record["text"]),"doi":doi,"source":record["source"],"document_sha256":row["checksum"]}

    def delete(self,owner,doi):
        with self.store.connect() as db:
            return db.execute("DELETE FROM research_docs_v3 WHERE owner=? AND doi=?",(owner,doi)).rowcount==1
