"""Bounded extractive scientific synthesis over explicit concept selections.

No free-text claims are generated. Editorial links are not logical deductions.
"""
from itertools import combinations
from .knowledge_bridges import eligible_documents,connect
from .knowledge_consistency import check_example,QuantityClaim

MAX_SELECTED=4
MAX_CHECKS=3

def citation(doc):
    return {"id":doc.id,"revision":doc.revision,"sha256":doc.digest}

def synthesize(docs,concept_ids,checks=()):
    if not isinstance(concept_ids,(list,tuple)) or not 1<=len(concept_ids)<=MAX_SELECTED:
        raise ValueError("Select one to four concepts")
    if any(not isinstance(i,str) or not 1<=len(i)<=80 for i in concept_ids) or len(set(concept_ids))!=len(concept_ids):
        raise ValueError("Distinct concept identifiers required")
    if not isinstance(checks,(list,tuple)) or len(checks)>MAX_CHECKS:
        raise ValueError("Too many numerical checks")
    current=eligible_documents(docs)
    if any(i not in current for i in concept_ids):
        raise LookupError("Selected concept unavailable")
    selected=[current[i] for i in concept_ids]
    used={d.id for d in selected}
    sections=[{"title":d.title,"domain":d.domain,"text":d.body,
               "citation":citation(d),"origin":"verbatim_editorial_summary"}
              for d in selected]
    connections=[]
    unresolved=[]
    for left,right in combinations(concept_ids,2):
        result=connect(current.values(),left,right)
        if result["status"]!="editorial_path":
            unresolved.append({"left":left,"right":right,"reason":"no_bounded_editorial_path"})
            continue
        path=[d["id"] for d in result["concepts"]]
        used.update(path)
        connections.append({"left":left,"right":right,"path":path,
                            "steps":[{"kind":edge["kind"],
                                      "explanation":edge["explanation"],
                                      "limitation":edge["limitation"],
                                      "citations":[citation(current[edge["left"]]),citation(current[edge["right"]])]}
                                     for edge in result["connections"]],
                            "origin":"editorial_teaching_path","logical_entailment_verified":False})
    findings=[]
    for item in checks:
        if not isinstance(item,(tuple,list)) or len(item)!=2 or not isinstance(item[0],str) or not isinstance(item[1],QuantityClaim):
            raise ValueError("Expected example ID and structured quantity claim")
        ident,claim=item
        result=check_example(current.values(),ident,claim)
        reference=result.pop("reference",None)
        if reference:
            used.add(reference["id"])
            result["citation"]=citation(current[reference["id"]])
        findings.append({"example_id":ident,**result})
    status="documented_outline"
    if any(f["status"]=="structured_conflict" for f in findings):
        status="conflict_requires_review"
    elif unresolved or any(f["status"] in {"not_comparable","reference_unavailable"} for f in findings):
        status="partial_documentation"
    return {"status":status,"selected_concepts":list(concept_ids),"sections":sections,
            "connections":connections,"unresolved_connections":unresolved,"numerical_checks":findings,
            "references":[current[i].public() for i in sorted(used)],
            "learning_activity":"Reformule les notions, explique les liens et indique les hypothèses nécessaires avant de proposer un nouvel exemple.",
            "limitations":["Les textes proviennent de résumés éditoriaux, pas de conclusions générées.",
                           "Les chemins pédagogiques ne constituent pas des implications logiques.",
                           "Les contrôles numériques ne vérifient que des affirmations structurées.",
                           "Les références ne sont pas certifiées par une revue scientifique indépendante."],
            "scientific_inference_verified":False,"independently_validated":False,
            "automatic_discovery":False,"training_performed":False}
