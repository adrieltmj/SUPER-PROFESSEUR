"""CPU-only G5 planning after the owner's two-cycle exception.

No tokenizer/model loading, training, provisioning or authorization of spending.
Fixed curricula are independent of all evaluation predictions.
"""
from collections import defaultdict, Counter
from .logos_omega_data import dataset, protected_keys, problem_key, recompute
from .logos_omega_foundation import DOMAINS, LANGS, digest, parse
from .logos_omega_gpu_anchored import anchored_selection, rewrite
from .logos_omega_gpu_balanced import balanced_selection
from .logos_omega_internal_diagnostic import diagnostic_rows, score
from .logos_omega_gpu_diagnostic import MODEL, REVISION
from .logos_omega_gpu_exam import BASE_SHA
from .logos_v3_provider import ADAPTER_SHA, MANIFEST_SHA

PROTOCOL = "g5-two-successive-cycles-v1"
CELLS = tuple(sorted((d,l,v) for d in DOMAINS for l in LANGS for v in (1,2,3)))
CORPUS_SHA = "21b570673d643910864b570db32a6d0db05810c56405a3f2f0ccab4191c127bf"

def cell(row):
    return row["topic"], row["language"], row["level"]

def plan():
    bank = list(dataset())
    if digest(bank) != CORPUS_SHA:
        raise ValueError("Frozen corpus commitment mismatch")
    original = anchored_selection()["rows"]
    exact = defaultdict(list)
    for r in original:
        if r["supervision_mode"] == "exact":
            exact[cell(r)].append(r)
    if set(exact) != set(CELLS) or any(len(v) != 2 for v in exact.values()):
        raise ValueError("Unexpected V3 replay curriculum")
    for rows in exact.values():
        rows.sort(key=lambda r:r["id"])
    known = {r["canonical_problem_id"] for r in original + balanced_selection()["rows"]}
    forbidden = protected_keys() | {
        problem_key(r["domain"],r["parameters"]) for r in diagnostic_rows()
    }
    used = set(known) | forbidden
    pools = defaultdict(list)
    for r in bank:
        pools[cell(r)].append(r)
    fresh = [{}, {}]
    for cycle in range(2):
        for k in CELLS:
            pool = sorted(pools[k],key=lambda r:digest([PROTOCOL,cycle,r["id"]]))
            row = next((r for r in pool if r["canonical_problem_id"] not in used),None)
            if row is None:
                raise ValueError("No distinct candidate")
            used.add(row["canonical_problem_id"])
            fresh[cycle][k] = rewrite(row,"exact")
    cycles = []
    for cycle in (1,2):
        rows, origins = [], []
        # Three passes, each containing every domain/language/level cell.
        for phase in range(3):
            order = sorted(CELLS,key=lambda k:digest([PROTOCOL,cycle,phase,k]))
            for k in order:
                if phase == 0:
                    row, origin = exact[k][0], "v3_replay"
                elif phase == 1:
                    row, origin = (exact[k][1],"v3_replay") if cycle==1 else (fresh[0][k],"cycle1_replay")
                else:
                    row, origin = fresh[cycle-1][k], "not_in_v2_v3_or_prior_planned_cycle"
                rows.append(row);origins.append(origin)
        keys = {r["canonical_problem_id"] for r in rows}
        if len(keys)!=108 or keys & forbidden or Counter(map(cell,rows))!=dict.fromkeys(CELLS,3):
            raise ValueError("Invalid cycle curriculum")
        for r in rows:
            if r["split"]!="train" or r["supervision_mode"]!="exact" or r["chosen"]!=recompute(r) or parse(r["chosen"],r["topic"]) is None:
                raise ValueError("Invalid supervision")
        cycles.append({"cycle":cycle,"parent":"pinned_v3" if cycle==1 else "cycle1_accepted_checkpoint",
                       "rows":rows,"origins":origins,"counts":dict(Counter(origins)),
                       "curriculum_sha256":digest(rows),"ordered_manifest_sha256":digest([rows,origins]),
                       "steps":108,"learning_rate":2e-5,"kl_weight":1.0,
                       "rank":8,"epochs":1,"token_budget":32768,"max_sequence_tokens":512})
    return {"protocol":PROTOCOL,"model":MODEL,"revision":REVISION,"corpus_sha256":CORPUS_SHA,
            "base_parameter_sha256":BASE_SHA,"v3_adapter_sha256":ADAPTER_SHA,
            "v3_manifest_sha256":MANIFEST_SHA,"cycles":cycles,
            "selection_uses_evaluation_outputs":False,"training_performed":False,
            "ready_to_train":False,"gpu_spending_authorized":False,"automatic_promotion":False,
            "requires_rights_and_pedagogy_review":True,"requires_tokenizer_preflight":True}

def metric_review(original_base, v3, parent, candidate, *, cycle):
    """Descriptive metrics only. Caller must verify identities and raw provenance.

    Reusing the internal diagnostic does not qualify G7.
    """
    if type(cycle) is not int or cycle not in (1,2):
        raise ValueError("Only two cycles permitted")
    if cycle==1 and parent!=v3:
        raise ValueError("Cycle 1 must compare against V3")
    comparisons = {name:score(before,candidate) for name,before in
                   (("parent",parent),("v3",v3),("original_base",original_base))}
    def retained(report):
        return report["retention"] is not None and report["retention"]>=0.95
    def no_regression(report):
        return all(c["after"]>=c["before"] for c in report["cells"].values())
    checks = {"parent_retention":retained(comparisons["parent"]),
              "v3_retention":retained(comparisons["v3"]),
              "parent_cell_nonregression":no_regression(comparisons["parent"]),
              "v3_cell_nonregression":no_regression(comparisons["v3"]),
              "parent_strict_gain":comparisons["parent"]["after"]>comparisons["parent"]["before"]}
    if cycle==2:
        checks["original_base_retention"]=retained(comparisons["original_base"])
        checks["original_base_cell_nonregression"]=no_regression(comparisons["original_base"])
    return {"protocol":PROTOCOL,"cycle":cycle,"comparisons":comparisons,"checks":checks,
            "internal_metrics_pass":all(checks.values()),"provenance_verified":False,
            "g5_accepted":False,"external_gate_passed":False,"automatic_promotion":False}

def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    result=plan()
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps({"protocol":PROTOCOL,"cycles":[{k:v for k,v in c.items() if k not in ("rows","origins")} for c in result["cycles"]],
                      "ready_to_train":False,"training_performed":False,"gpu_spending_authorized":False},indent=2))

if __name__=="__main__":
    main()
