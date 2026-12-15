import pytest
from super_professeur.sapiens_final_gate import regrade
from super_professeur.sapiens_training import MODEL,REVISION

def test_wrong_model_rejected():
    with pytest.raises(ValueError):regrade({"model":"LOGOS","revision":REVISION})

def test_wrong_corpus_rejected():
    with pytest.raises(ValueError):regrade({"model":MODEL,"revision":REVISION,"corpus":{}})

from copy import deepcopy
from super_professeur.sapiens_curriculum_v2 import generate, validate
from super_professeur.sapiens_replay_v2 import prepare
from super_professeur.sapiens_generalization import generate as robustness
from super_professeur.sapiens_retention import anchors,generate as retention
from super_professeur.sapiens_multidisciplinary import generate as multidisciplinary
from super_professeur.sapiens_independent import digest,BUDGET

def observation(rows,good=True):
    return {"total":len(rows),"records":[{"id":r["id"],"completed":True,
        "output":r["chosen"] if good else "UNSUPPORTED"} for r in rows]}

def stage(n,start,end):
    return {"examples":n,"optimizer_steps":n//4,"epochs":1,
            "weights_changed":True,"base_unchanged":True,
            "adapter_before_sha256":start*64,"adapter_after_sha256":end*64,
            "base_before_sha256":"f"*64,"base_after_sha256":"f"*64,
            "losses":[1.0]*(n//4)}

@pytest.fixture(scope="module")
def complete_report():
    splits=generate()
    training_obs=observation(splits["train"],False)
    target,control,selection=prepare(training_obs)
    rehearsal=anchors()
    n=len(target)+len(rehearsal)
    selection.update(anchor_ids=[r["id"] for r in rehearsal],total_examples_per_arm=n,total_optimizer_steps_per_arm=n//4)
    suites={"validation":splits["validation"],"transfer":splits["transfer"],"robustness":robustness()}
    def all_suites(good):return {k:observation(v,good) for k,v in suites.items()}
    p,k=multidisciplinary()
    def direct(rev):
        return {"model_identity":MODEL+"@"+REVISION+"#adapter:"+rev*64,
                "prompts_sha256":digest(p),"key_sha256":digest(k),"budget":BUDGET,
                "records":[{"id":r["id"],"completed":True,"output":k[r["id"]]["expected"]} for r in p]}
    return {"model":MODEL,"revision":REVISION,"corpus":validate(splits),
            "training_observations":training_obs,"selection":selection,
            "initial":stage(384,"a","b"),"training":{"control":stage(n,"b","c"),"targeted":stage(n,"b","d")},
            "shared":all_suites(False),"reports":{"control":all_suites(False),"targeted":all_suites(True)},
            "retention_reference":observation(retention()),"retention_reports":{"control":observation(retention()),"targeted":observation(retention())},
            "direct_reports":{name:direct(rev) for name,rev in (("shared","b"),("control","c"),("targeted","d"))},
            "result":{"targeted_pilot_passed":False}}

def test_full_report_regraded_not_promoted(complete_report):
    r=regrade(complete_report)
    assert r["pilot_thresholds_met"]
    assert not r["release_ready"] and not r["weights_independently_verified"]

@pytest.mark.parametrize("kind",["loss","snapshot","transfer"])
def test_full_report_detects_failures(complete_report,kind):
    r=deepcopy(complete_report)
    if kind=="loss":r["training"]["targeted"]["losses"][0]=float("inf")
    elif kind=="snapshot":r["training"]["targeted"]["adapter_before_sha256"]="e"*64
    else:
        for row in r["reports"]["targeted"]["transfer"]["records"]:row["output"]="UNSUPPORTED"
    assert not regrade(r)["pilot_thresholds_met"]

def test_adapter_binding(complete_report):
    r=deepcopy(complete_report)
    r["direct_reports"]["targeted"]["model_identity"]=r["direct_reports"]["control"]["model_identity"]
    with pytest.raises(ValueError):regrade(r)
