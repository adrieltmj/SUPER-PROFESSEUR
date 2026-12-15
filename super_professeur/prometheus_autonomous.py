"""Bounded operator-controlled research cycles and snapshot-bound review packets."""
from collections import Counter
from .science import digest
from .prometheus_research_plan import prepare,run
from .prometheus_federation import acquire,search
from .prometheus_reading import classify,measurement_rows
from .prometheus_publications import evidence
from .prometheus_documents import passages
from .knowledge import terms
import re

def proposal(topic,providers,rows=5):
    if not isinstance(topic,str) or not 1<=len(topic.strip())<=160 or any(ord(c)<32 for c in topic):
        raise ValueError("Short public research topic required")
    topic=" ".join(topic.split())
    if not terms(topic):raise ValueError("Search terms required")
    # Generate only two predictable public query variants; no private retrieval or model prompts.
    return prepare(topic,[topic,topic+" systematic review"],providers,rows)

def cycle(index,native,plan,*,allow_network=False,public_topics_confirmed=False,acquirer=acquire):
    if allow_network is not True or public_topics_confirmed is not True:raise ValueError("Explicit public network consent required")
    if not isinstance(plan,dict) or plan!=proposal(plan.get("topic"),plan.get("providers"),plan.get("rows")):raise ValueError("Unexpected plan")
    before=search(index,native,plan["topic"],20)["results"]
    report=run(index,native,plan,allow_network=True,public_topics_confirmed=True,acquirer=acquirer)
    after=search(index,native,plan["topic"],20)["results"]
    def fingerprints(items):
        return {r["id"]:digest([{k:v for k,v in s.items() if k!="updated_at"} for s in r["sources"]]) for r in items}
    old,new=fingerprints(before),fingerprints(after)
    data={"plan_sha256":plan["plan_sha256"],"acquisition":report,"results":after,
          "new_to_top20":sorted(new.keys()-old.keys()),"changed_in_both_top20":sorted(k for k in old.keys()&new.keys() if old[k]!=new[k]),
          "no_longer_in_top20":sorted(old.keys()-new.keys()),"ranking_scope":"local_top20_not_full_provider_inventory",
          "scientific_obsolescence_proved":False,"scientific_claim_verified":False,"automatic_training":False,
          "background_daemon_started":False,"global_budget_enforced":False}
    return data|{"report_sha256":digest(data)}

def packet(documents,owner,dois,query,limit=12):
    if not isinstance(dois,list) or not 2<=len(dois)<=6 or any(not isinstance(d,str) for d in dois) or len(set(dois))!=len(dois):raise ValueError("Two to six distinct DOI records required")
    if not isinstance(query,str) or not 1<=len(query.strip())<=300 or type(limit) is not int or not 2<=limit<=20:raise ValueError("Invalid reading query or limit")
    q=terms(query)
    if not q:raise ValueError("Search terms required")
    records=documents._verified_records(owner)
    if not set(dois)<=records.keys():raise LookupError("Document unavailable")
    bindings=[];groups={}
    for doi in sorted(dois):
        r,h=records[doi];text=r["text"];head=classify(text);ranges=[]
        bindings.append({"doi":doi,"sha256":h})
        if not head:ranges=[(0,len(text),"unclassified")]
        else:
            if head[0][0]>0:ranges.append((0,head[0][0],"unclassified"))
            ranges.extend((end,head[i+1][0] if i+1<len(head) else len(text),kind) for i,(_,end,kind) in enumerate(head))
        rows=[]
        for start,end,kind in ranges:
            for a,b,excerpt in passages(text[start:end]):
                match=sorted(q&terms(excerpt))
                if match:rows.append(evidence(r,h,start+a,start+b)|{"section":kind,"matched_terms":match,"score":len(match)})
        rows.sort(key=lambda x:(-x["score"],x["start"]))
        # First cover different sections in each document.
        seen=set();diverse=[]
        for row in rows:
            if row["section"] not in seen:diverse.append(row);seen.add(row["section"])
        groups[doi]=diverse+[r for r in rows if r not in diverse]
    selected=[];i=0
    while len(selected)<limit:
        round_rows=[groups[d][i] for d in sorted(groups) if i<len(groups[d])]
        if not round_rows:break
        selected.extend(round_rows[:limit-len(selected)]);i+=1
    data={"query":query,"documents":bindings,"evidence":selected,"matched_documents":sorted({r["doi"] for r in selected}),
          "missing_query_matches":sorted(d for d in groups if not groups[d]),"section_counts":dict(Counter(r["section"] for r in selected)),
          "selection":"balanced_exact_passages","independence_verified":False,"peer_review_verified":False,
          "scientific_claim_verified":False,"eligible_for_training":False}
    return data|{"report_sha256":digest(data)}

def verify_packet(documents,owner,report):
    if not isinstance(report,dict) or not isinstance(report.get("documents"),list) or not 2<=len(report["documents"])<=6:
        raise ValueError("Invalid packet")
    data={k:v for k,v in report.items() if k!="report_sha256"}
    if digest(data)!=report.get("report_sha256"):raise ValueError("Packet checksum mismatch")
    records=documents._verified_records(owner);seen=set();stale=[]
    for item in report["documents"]:
        if not isinstance(item,dict) or set(item)!={"doi","sha256"} or not isinstance(item["doi"],str) or item["doi"] in seen or not isinstance(item["sha256"],str) or not re.fullmatch("[a-f0-9]{64}",item["sha256"]):raise ValueError("Invalid document binding")
        doi=item["doi"];seen.add(doi)
        if doi not in records or records[doi][1]!=item["sha256"]:stale.append(doi)
    # Validate exact quotations against the same snapshot, not just their self-reported hashes.
    excerpts=report.get("evidence")
    if not isinstance(excerpts,list) or len(excerpts)>20:raise ValueError("Invalid evidence list")
    for e in excerpts:
        if not isinstance(e,dict) or not isinstance(e.get("doi"),str) or e["doi"] not in seen or type(e.get("start")) is not int or type(e.get("end")) is not int:raise ValueError("Invalid evidence reference")
        doi=e["doi"]
        if doi in stale:continue
        r,h=records[doi];a,b=e["start"],e["end"]
        if not 0<=a<b<=len(r["text"]) or b-a>800 or any(e.get(k)!=v for k,v in evidence(r,h,a,b).items()):raise ValueError("Evidence differs from source")
    return {"packet_sha256":report["report_sha256"],"status":"review_required" if stale else "source_versions_current",
            "stale_or_missing_dois":stale,"current_excerpts_checked":True,"scientific_claim_verified":False,
            "teaching_as_fact_allowed":False,"automatic_training_allowed":False}

def learning_review(training_outputs,before,after,*,limit=128):
    # Never turn user documents, retrieved excerpts or self-reported scores into training data.
    from .sapiens_refinement import replay_round
    from .sapiens_replay_guard import retention
    replay=replay_round(training_outputs,limit)
    gate=retention(before,after)
    data={"replay_sha256":replay["report_sha256"],"retention":gate,
          "status":"candidate_requires_independent_review" if gate["internal_gate_passed"] else "withhold_candidate",
          "private_documents_used_for_training":False,"training_started":False,"automatic_promotion":False}
    return data|{"report_sha256":digest(data)}
