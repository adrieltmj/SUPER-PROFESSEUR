from collections import Counter
import pytest
from super_professeur import logos_g5_adaptation_plan as g
from super_professeur.logos_omega_foundation import digest
from super_professeur.logos_omega_data import recompute

@pytest.fixture(scope="module")
def planned():
    return g.plan()

def test_fixed_cycle_plan(planned):
    assert planned["corpus_sha256"]==g.CORPUS_SHA
    assert len(planned["cycles"])==2
    assert not planned["ready_to_train"] and not planned["gpu_spending_authorized"]
    assert not planned["selection_uses_evaluation_outputs"]
    for c in planned["cycles"]:
        assert len(c["rows"])==len(c["origins"])==108
        assert c["curriculum_sha256"]==digest(c["rows"])
        assert c["ordered_manifest_sha256"]==digest([c["rows"],c["origins"]])
        assert Counter(map(g.cell,c["rows"]))==dict.fromkeys(g.CELLS,3)
        assert len({r["canonical_problem_id"] for r in c["rows"]})==108
        assert all(r["chosen"]==recompute(r) for r in c["rows"])

def test_replay_chain_and_novelty(planned):
    a,b=planned["cycles"]
    assert a["parent"]=="pinned_v3" and b["parent"]=="cycle1_accepted_checkpoint"
    assert a["counts"]=={"v3_replay":72,"not_in_v2_v3_or_prior_planned_cycle":36}
    assert b["counts"]=={"v3_replay":36,"cycle1_replay":36,"not_in_v2_v3_or_prior_planned_cycle":36}
    def keys(c,origin=None):
        return {r["canonical_problem_id"] for r,o in zip(c["rows"],c["origins"]) if origin is None or o==origin}
    novel="not_in_v2_v3_or_prior_planned_cycle"
    assert keys(b,"cycle1_replay")==keys(a,novel)
    assert not keys(b,novel)&keys(a)
    assert keys(b,"v3_replay")<=keys(a,"v3_replay")

@pytest.fixture
def metric_inputs(monkeypatch):
    import super_professeur.logos_omega_internal_diagnostic as diag
    rows=diag.diagnostic_rows()
    monkeypatch.setattr(diag,"diagnostic_rows",lambda:rows)
    correct={r["id"]:recompute({"topic":r["domain"],"parameters":r["parameters"]}) for r in rows}
    ids=list(correct)
    def result(indices):
        return {i:correct[i] if n in indices else "" for n,i in enumerate(ids)}
    return result

def test_metric_gain_and_retention(metric_inputs):
    f=metric_inputs
    base=f(set(range(26)));v3=f(set(range(38)));c1=f(set(range(40)))
    r=g.metric_review(base,v3,v3,c1,cycle=1)
    assert r["internal_metrics_pass"] and not r["g5_accepted"]
    c2=f(set(range(42)))
    assert g.metric_review(base,v3,c1,c2,cycle=2)["internal_metrics_pass"]

def test_metric_stagnation_and_loss(metric_inputs):
    f=metric_inputs
    base=f(set(range(26)));v3=f(set(range(38)))
    assert not g.metric_review(base,v3,v3,v3,cycle=1)["internal_metrics_pass"]
    changed=f(set(range(3,45)))
    r=g.metric_review(base,v3,v3,changed,cycle=1)
    assert not r["checks"]["parent_retention"] and not r["internal_metrics_pass"]

def test_final_original_base_retention_is_required(metric_inputs):
    f=metric_inputs
    base=f(set(range(26)))
    v3=f(set(range(2,40)));c1=f(set(range(2,41)));c2=f(set(range(2,42)))
    r=g.metric_review(base,v3,c1,c2,cycle=2)
    assert not r["checks"]["original_base_retention"] and not r["internal_metrics_pass"]

def test_wrong_cycle_parent_and_incomplete_rejected(metric_inputs):
    f=metric_inputs
    base=f(set(range(26)));v3=f(set(range(38)))
    with pytest.raises(ValueError):
        g.metric_review(base,v3,base,v3,cycle=1)
    with pytest.raises(ValueError):
        g.metric_review(base,v3,v3,v3,cycle=3)
    with pytest.raises(ValueError):
        g.metric_review(base,v3,v3,{},cycle=1)
