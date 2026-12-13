import asyncio
from super_professeur.sapiens_holdout import acceptance,development_indices,run,HOLDOUT_SEED,holdout_indices
from super_professeur.sapiens_gsm8k import SHA256
from super_professeur.contracts import ModelResponse

def fixture():
    excluded=development_indices(1319)
    rows=[{"index":i,"expected":"5","direct":"5","indexed":"5","direct_passed":True,"indexed_passed":True,"direct_completed":True,"indexed_status":"candidate"}
          for i in holdout_indices(1319)]
    return {"sample_size":24,"seed":HOLDOUT_SEED,"excluded_indices":excluded,"records":rows,"dataset_sha256":SHA256}

def test_quality_gate():
    report=fixture()
    assert acceptance(report)["provisional_quality_gate_passed"]
    for r in report["records"][:7]:
        r["indexed"]="6";r["indexed_passed"]=False
    assert not acceptance(report)["provisional_quality_gate_passed"]

def test_reused_case_rejected():
    report=fixture()
    report["records"][0]["index"]=report["excluded_indices"][0]
    assert not acceptance(report)["checks"]["disjoint_24_cases"]

def test_duplicate_rejected():
    report=fixture()
    report["records"][0]["index"]=report["records"][1]["index"]
    assert not acceptance(report)["provisional_quality_gate_passed"]

def test_provider_error():
    report=fixture()
    report["records"][0]["indexed_status"]="provider_unavailable"
    assert not acceptance(report)["provisional_quality_gate_passed"]

def test_disjoint_actual_selection():
    class Fake:
        async def generate(self,req):
            assert "SECRET_REFERENCE" not in req.instruction
            return ModelResponse("N1+N2" if "quantity labels" in req.instruction else "5","fake")
    rows=[{"question":"Add 2 and 3","answer":"SECRET_REFERENCE #### 5"} for i in range(50)]
    result=asyncio.run(run(Fake(),rows))
    assert result["acceptance"]["provisional_quality_gate_passed"]
    assert not set(result["excluded_indices"])&{r["index"] for r in result["records"]}
    assert not result["acceptance"]["independent_review"]


def test_wrong_answer_despite_green_flag():
    report=fixture()
    report["records"][0]["direct"]="999"
    assert not acceptance(report)["checks"]["score_flags_consistent"]

def test_wrong_dataset():
    report=fixture()
    report["dataset_sha256"]="0"*64
    assert not acceptance(report)["checks"]["disjoint_24_cases"]

def test_changed_exclusion():
    report=fixture()
    report["excluded_indices"]=[]
    assert not acceptance(report)["checks"]["disjoint_24_cases"]

def test_different_disjoint_sample_rejected():
    report=fixture()
    used={r["index"] for r in report["records"]}|set(report["excluded_indices"])
    report["records"][0]["index"]=next(i for i in range(1319) if i not in used)
    assert not acceptance(report)["checks"]["disjoint_24_cases"]
