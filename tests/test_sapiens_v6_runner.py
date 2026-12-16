import pytest
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v6_experiment import experiment
from super_professeur.sapiens_v6_runner import authorize,prepare,check_deadline,BudgetExceeded

def test_authorization():
    h=digest(experiment())
    for mode,confirm in [("train","PREFLIGHT-V6"),("train",None),("preflight","TRAIN-V6"),("plan","TRAIN-V6")]:
        with pytest.raises(ValueError):authorize(mode,confirm,h)
    with pytest.raises(ValueError):authorize("train","TRAIN-V6","a"*64)
    authorize("preflight","PREFLIGHT-V6",h)
    authorize("train","TRAIN-V6",h)

def test_budget():
    with pytest.raises(BudgetExceeded):check_deadline(-1)

def test_prepared_batches():
    class Tiny:
        eos_token_id=0
        def apply_chat_template(self,*args,**kwargs):return [1,2,3]
        def encode(self,*args,**kwargs):return [4,5]
    p,entries=prepare(Tiny())
    assert len(entries)==24 and p["positives"]==96
    assert all(len(pos)==4 and len(neg)<=2 for pos,neg in entries)
    assert sum(len(neg) for _,neg in entries)==p["negatives"]

def test_guard_before_side_effect(tmp_path):
    from super_professeur.sapiens_v6_runner import execute
    out=tmp_path/"not-created"
    with pytest.raises(ValueError):execute("train",None,digest(experiment()),tmp_path/"v3.zip",tmp_path/"v5.zip",out)
    assert not out.exists()

def test_preflight_required_before_side_effect(tmp_path):
    from super_professeur.sapiens_v6_runner import execute
    out=tmp_path/"not-created"
    with pytest.raises(ValueError,match="Separate verified preflight"):
        execute("train","TRAIN-V6",digest(experiment()),tmp_path/"v3.zip",tmp_path/"v5.zip",out)
    assert not out.exists()

def test_preflight_timing_and_recovery():
    from super_professeur.sapiens_v6_runner import validate_preflight
    p=experiment();h=digest(p);a=p["initial_adapter_sha256"]
    r={"experiment_sha256":h,"training_performed":False,"initial_adapter_sha256":a,
       "base_sha256":"b"*64,"environment_sha256":"c"*64,"tokenizer_sha256":"d"*64,
       "baseline_observations_sha256":"a"*64,
       "perturbation_restore":{"before_sha256":a,"restored_sha256":a,"perturbed_sha256":"e"*64},
       "tokenizer":{"experiment_sha256":h,"evaluation_checks":76},
       "evaluation_seconds":50,"setup_seconds":30}
    assert validate_preflight(r,h,digest(r))==r
    for patch in ({"evaluation_seconds":210},{"setup_seconds":106},{"training_performed":True},
                  {"perturbation_restore":{"before_sha256":a,"restored_sha256":a,"perturbed_sha256":a}}):
        bad={**r,**patch}
        with pytest.raises(ValueError):validate_preflight(bad,h,digest(bad))
    with pytest.raises(ValueError):validate_preflight(r,h,"f"*64)

def test_baseline_must_match_before_optimization():
    from super_professeur.sapiens_v6_runner import verify_baseline
    checkpoint={"development":{"records":[1]},"methods":{"records":[2]}}
    h=digest([checkpoint["development"],checkpoint["methods"]])
    verify_baseline(checkpoint,h)
    with pytest.raises(RuntimeError,match="optimization forbidden"):
        verify_baseline(checkpoint,"f"*64)

def test_supervisor_timeout_and_failure(monkeypatch):
    import super_professeur.sapiens_v6_runner as runner
    class FakeProcess:
        def __init__(self,alive,code):
            self.alive=alive;self.exitcode=code;self.killed=False
        def start(self):pass
        def join(self,timeout):pass
        def is_alive(self):return self.alive
        def kill(self):self.killed=True;self.alive=False
    class Context:
        def __init__(self,process):self.process=process
        def Process(self,**kwargs):return self.process
    for alive,code,error in ((True,None,runner.BudgetExceeded),(False,1,RuntimeError),(False,0,None)):
        proc=FakeProcess(alive,code)
        monkeypatch.setattr(runner.multiprocessing,"get_context",lambda _:Context(proc))
        if error:
            with pytest.raises(error):runner.run_supervised((),seconds=10)
        else:runner.run_supervised((),seconds=10)
        assert proc.killed==alive
