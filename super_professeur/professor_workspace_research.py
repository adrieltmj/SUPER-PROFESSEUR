"""Local hypothesis ledger. Recorded evidence is not independently verified.

A content digest identifies a normalized snapshot, not its truth or provenance.
No external retrieval, automated truth promotion, training or persistent storage.
"""
import hashlib
import json
from .professor_workspace_documents import clean

def record(value,keys):
    if type(value) is not dict or set(value)!=set(keys):
        raise ValueError("Invalid record fields")
    return value

def items(value,limit):
    if type(value) is not list or len(value)>limit:raise ValueError("Record count limit")
    return value

def review(draft):
    record(draft,("hypothesis","prediction","sources","evidence","experiments"))
    d={"hypothesis":clean(draft["hypothesis"],1000,True),"prediction":clean(draft["prediction"],2000,True),
       "sources":[],"evidence":[],"experiments":[]}
    ids=set()
    for source in items(draft["sources"],30):
        record(source,("id","citation","locator"))
        sid=clean(source["id"],32,True,True)
        if not sid.isascii() or not sid.isalnum() or sid in ids:raise ValueError("Invalid or duplicate source ID")
        ids.add(sid)
        d["sources"].append({"id":sid,"citation":clean(source["citation"],600,True),
                             "locator":clean(source["locator"],600,True,True)})
    counts={"supports":0,"contradicts":0,"inconclusive":0}
    used=set()
    for entry in items(draft["evidence"],60):
        record(entry,("source_id","stance","observation","limitation"))
        sid=clean(entry["source_id"],32,True,True);stance=entry["stance"]
        if sid not in ids or type(stance) is not str or stance not in counts:raise ValueError("Unknown source or stance")
        e={"source_id":sid,"stance":stance,"observation":clean(entry["observation"],2000,True),
           "limitation":clean(entry["limitation"],1000,True)}
        signature=(sid,e["observation"].casefold())
        if signature in used:raise ValueError("Duplicate observation")
        used.add(signature);counts[stance]+=1;d["evidence"].append(e)
    for experiment in items(draft["experiments"],20):
        record(experiment,("method","expected","result","limitations","replication"))
        status=experiment["replication"]
        if type(status) is not str or status not in ("planned","reported","independent_reported"):raise ValueError("Unknown replication status")
        e={k:clean(experiment[k],2000,k in ("method","expected","limitations")) for k in ("method","expected","result","limitations")}
        if status!="planned" and not e["result"]:raise ValueError("Result required")
        if status=="planned" and e["result"]:raise ValueError("Planned experiment cannot have a result")
        e["replication"]=status;d["experiments"].append(e)
    canonical=json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")
    if len(canonical)>256000:raise ValueError("Snapshot size limit")
    conflict=bool(counts["supports"] and counts["contradicts"])
    if conflict:status="conflicting_reports"
    elif counts["contradicts"]:status="counterevidence_reported"
    elif counts["supports"]:status="support_reported"
    else:status="insufficient_evidence"
    warnings=[]
    if conflict:warnings.append("Les observations déclarées divergent ; comparer méthodes et conditions.")
    if not d["sources"]:warnings.append("Aucune source enregistrée.")
    if not any(e["replication"]=="independent_reported" for e in d["experiments"]):warnings.append("Aucune reproduction indépendante déclarée.")
    warnings.append("Sources, observations et reproductions non vérifiées ; aucune conclusion scientifique automatique.")
    return {"draft":d,"sha256":hashlib.sha256(canonical).hexdigest(),"counts":counts,"status":status,
            "warnings":warnings,"scientifically_validated":False,"training_authorized":False,
            "source_verification_performed":False,"independence_verified":False}
