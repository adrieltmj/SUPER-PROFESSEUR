"""SUPREME VI: controlled hypothesis revision on fresh development data.

The previous test is used only to identify failure. No reserved labels enter
the revised fit. A separate committed key evaluates the frozen proposal.
"""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from .genesis_discovery import parse,discover,fit_candidates,mse,predict as value,serialized,bounded_number
from .genesis_external import validate_sheet,valid_hash,read
from .genesis_certificates import checksum

VERSION="genesis-hypothesis-revision-v1"

def implementation_digest():
    root=Path(__file__).parent
    files=("genesis_revision.py","genesis_discovery.py","genesis_external.py","genesis_certificates.py","math_tools.py","science.py")
    return checksum({n:sha256((root/n).read_bytes()).hexdigest() for n in files})

def prepare(previous,sheet):
    if not isinstance(previous,dict) or previous.get("protocol")!="genesis-sparse-polynomial-v1":
        raise ValueError("Expected previous induction report")
    if checksum({k:v for k,v in previous.items() if k!="sha256"})!=previous.get("sha256"):
        raise ValueError("Previous report checksum mismatch")
    if discover(previous["request"])!=previous:
        raise ValueError("Previous report does not reproduce")
    if previous["within_preregistered_rmse_tolerance"]:
        raise ValueError("Revision requires an observed failure of the old model")
    old_n,_,_,_,old_groups=parse(previous["request"])
    n,degree,terms,tolerance,new_groups=validate_sheet(sheet)
    if n!=old_n:raise ValueError("Revision must retain variable dimension")
    old_points={x for rows in old_groups.values() for x,_ in rows}
    new_points={x for rows in new_groups.values() for x,_ in rows}
    if old_points&new_points:raise ValueError("Fresh evaluation/development overlaps previous observations")
    old_model=tuple((tuple(t["powers"]),Fraction(t["coefficient"])) for t in previous["selected_model"])
    return n,degree,terms,tolerance,old_groups,new_groups,old_model

def propose(previous,sheet):
    n,degree,terms,tolerance,old,new,incumbent=prepare(previous,sheet)
    development={"previous_train":old["train"],"previous_validation":old["validation"],
                 "fresh_train":new["train"],"fresh_validation":new["validation"]}
    old_errors={k:mse(incumbent,rows) for k,rows in development.items()}
    # Keep historical and fresh training observations, excluding all prior
    # validation and test labels from fitting. Use fresh validation to rank.
    ranked,_,attempted,singular=fit_candidates(old["train"]+new["train"],new["validation"],n,degree,terms)
    feasible=[]
    for model in ranked:
        errors={k:mse(model,rows) for k,rows in development.items()}
        if (errors["fresh_validation"]<old_errors["fresh_validation"]
            and errors["fresh_train"]<=tolerance*tolerance
            and errors["fresh_validation"]<=tolerance*tolerance
            and all(errors[k]<=old_errors[k] for k in development)):
            feasible.append((model,errors))
    selected,errors=feasible[0] if feasible else (incumbent,old_errors)
    ties=sum(e["fresh_validation"]==errors["fresh_validation"] for _,e in feasible[1:])
    rows=[{"id":q["id"],"incumbent":str(value(incumbent,x)),"candidate":str(value(selected,x))}
          for q,(x,_) in zip(sheet["questions"],new["test"])]
    return {"protocol":VERSION,"previous_sha256":previous["sha256"],"sheet_sha256":checksum(sheet),
            "key_sha256":sheet["key_sha256"],"implementation_sha256":implementation_digest(),
            "status":"revision_proposed" if feasible else "no_supported_revision",
            "diagnosis":{"previous_failure_partitions":[k for k,e in previous["mse"].items()
                    if Fraction(e)>Fraction(previous["request"]["tolerance"])**2],
                         "cause_established":False},
            "incumbent_model":serialized(incumbent),"candidate_model":serialized(selected),
            "incumbent_development_mse":{k:str(v) for k,v in old_errors.items()},
            "candidate_development_mse":{k:str(v) for k,v in errors.items()},
            "search":{"attempted_supports":attempted,"singular_supports":singular,
                      "admissible_revisions":len(feasible),"equal_fresh_validation_alternatives":ties},
            "predictions":rows,"prior_test_labels_used_for_fit":False,
            "reserved_labels_received":False,"automatic_promotion":False}

def score(previous,sheet,key,proposal,*,proposal_sha256):
    if not valid_hash(proposal_sha256) or checksum(proposal)!=proposal_sha256:
        raise ValueError("Proposal differs from frozen commitment")
    if checksum(key)!=sheet.get("key_sha256"):raise ValueError("Key differs from commitment")
    if proposal!=propose(previous,sheet):raise ValueError("Frozen proposal or implementation mismatch")
    if not isinstance(key,dict) or set(key)!={"suite","answers"} or key["suite"]!=sheet["suite"]:
        raise ValueError("Invalid answer key")
    answers=key["answers"]
    if not isinstance(answers,list) or len(answers)!=len(sheet["questions"]):raise ValueError("Answer count mismatch")
    actual={}
    for r in answers:
        if not isinstance(r,dict) or set(r)!={"id","y"} or not isinstance(r["id"],str) or r["id"] in actual:
            raise ValueError("Invalid or duplicate answer")
        actual[r["id"]]=bounded_number(r["y"])
    if set(actual)!={q["id"] for q in sheet["questions"]}:raise ValueError("Answer IDs mismatch")
    tolerance=bounded_number(sheet["tolerance"])
    old_sse=new_sse=Fraction(0);old_hits=new_hits=lost=0;records=[]
    for row in proposal["predictions"]:
        y=actual[row["id"]]
        a=abs(Fraction(row["incumbent"])-y);b=abs(Fraction(row["candidate"])-y)
        old_ok=a<=tolerance;new_ok=b<=tolerance
        old_sse+=a*a;new_sse+=b*b;old_hits+=old_ok;new_hits+=new_ok;lost+=old_ok and not new_ok
        records.append({**row,"observed":str(y),"incumbent_absolute_error":str(a),"candidate_absolute_error":str(b),
                        "incumbent_within_tolerance":old_ok,"candidate_within_tolerance":new_ok})
    n=len(records)
    checks={"revision_proposed":proposal["status"]=="revision_proposed",
            "unambiguous_fresh_validation":proposal["search"]["equal_fresh_validation_alternatives"]==0,
            "strict_fresh_test_mse_improvement":new_sse<old_sse,
            "fresh_test_rmse_within_tolerance":new_sse/n<=tolerance*tolerance,
            "at_least_80_percent_within_tolerance":5*new_hits>=4*n,
            "no_lost_incumbent_successes":lost==0}
    passed=all(checks.values())
    result={"protocol":VERSION,"previous_sha256":previous["sha256"],"sheet_sha256":checksum(sheet),
            "proposal_sha256":proposal_sha256,"key_sha256":checksum(key),
            "implementation_sha256":proposal["implementation_sha256"],
            "status":"revision_supported_on_supplied_data" if passed else "revision_not_qualified",
            "checks":checks,"incumbent":{"mse":str(old_sse/n),"within_tolerance":old_hits},
            "candidate":{"mse":str(new_sse/n),"within_tolerance":new_hits},"lost_incumbent_successes":lost,
            "records":records,"candidate_model":proposal["candidate_model"],
            "retention_scope":"historical development and fresh test only",
            "commitments_verified":True,"external_authorship_verified":False,
            "independently_validated":False,"physical_validation":False,"scientific_discovery_verified":False,
            "neural_training_performed":False,"automatic_promotion":False,
            "limitations":["Disjoint input coordinates do not prove independent provenance or blindness.",
                           "Revision uses a bounded polynomial family and declared tolerances.",
                           "Historical validation is reused for a retention gate, not as independent evidence.",
                           "Use a newly committed evaluation suite for each subsequent revision. No persistent promotion is performed."],
            "method_for_learner":["Consigner l'échec de l'hypothèse initiale sans inventer sa cause.",
                                  "Recueillir de nouvelles observations et réserver leurs réponses de test.",
                                  "Ajuster les modèles uniquement sur les données d'apprentissage anciennes et nouvelles.",
                                  "Rechercher un gain sur la nouvelle validation sans dégrader les anciennes données de développement.",
                                  "Figer les prédictions, puis comparer les deux hypothèses sur les nouvelles réponses réservées.",
                                  "Conserver aussi les échecs; demander une reproduction externe avant de promouvoir une loi."]}
    result["sha256"]=checksum(result)
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("propose")
    p.add_argument("previous",type=Path);p.add_argument("sheet",type=Path);p.add_argument("--output",type=Path,required=True)
    s=sub.add_parser("score")
    for name in ("previous","sheet","key","proposal"):s.add_argument(name,type=Path)
    s.add_argument("--proposal-sha256",required=True);s.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    try:
        previous=read(args.previous);sheet=read(args.sheet)
        result=propose(previous,sheet) if args.command=="propose" else score(previous,sheet,read(args.key),read(args.proposal),proposal_sha256=args.proposal_sha256)
        with args.output.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2,allow_nan=False)
    except (ValueError,TypeError,KeyError,RecursionError) as exc:parser.exit(1,str(exc)+"\n")
    print(json.dumps({"status":result["status"],"sha256":checksum(result)},indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
