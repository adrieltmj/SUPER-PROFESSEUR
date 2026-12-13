import asyncio
from super_professeur.sapiens_holdout import acceptance,development_indices,run,HOLDOUT_SEED
from super_professeur.contracts import ModelResponse

def fixture():
    excluded=development_indices(1319)
    rows=[{"index":i,"direct_passed":True,"indexed_passed":True,"direct_completed":True,"indexed_status":"candidate"}
          for i in [x for x in range(1319) if x not in excluded][:24]]
    return {"sample_size":24,"seed":HOLDOUT_SEED,"excluded_indices":excluded,"records":rows}

def test_quality_gate():
    report=fixture()
    assert acceptance(report)["provisional_quality_gate_passed"]
    for r in report["records"][:7]:r["indexed_passed"]=False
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
