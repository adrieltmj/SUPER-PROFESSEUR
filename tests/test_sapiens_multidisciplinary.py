import pytest
from collections import Counter
from super_professeur.sapiens_multidisciplinary import generate,compare
from super_professeur.sapiens_independent import digest,BUDGET

def report(identity):
    p,k=generate()
    return {"model_identity":identity,"prompts_sha256":digest(p),"key_sha256":digest(k),
            "budget":BUDGET,"records":[{"id":x["id"],"completed":True,"output":k[x["id"]]["expected"]} for x in p]}

def test_balanced_reproducible():
    p,k=generate()
    assert (p,k)==generate()
    assert len(p)==len(k)==60
    assert set(Counter(x["domain"] for x in p).values())=={12}
    assert set(Counter(x["id"].split("-")[1] for x in p).values())=={30}

def test_valid_comparison():
    r=compare(report("shared"),report("control"),report("targeted"))
    assert r["multidisciplinary_pilot_passed"] and not r["independent_validation"]

def test_regression_and_critical_failure():
    s,c,t=map(report,("shared","control","targeted"))
    t["records"][0]["output"]="999"
    assert not compare(s,c,t)["multidisciplinary_pilot_passed"]
    t=report("targeted")
    _,k=generate()
    i=next(i for i,r in enumerate(t["records"]) if k[r["id"]]["critical"])
    t["records"][i]["output"]="YES" if t["records"][i]["output"]=="NO" else "NO"
    assert not compare(s,c,t)["multidisciplinary_pilot_passed"]

def test_tampered_key_commitment():
    s,c,t=map(report,("shared","control","targeted"))
    t["key_sha256"]="0"*64
    with pytest.raises(ValueError):compare(s,c,t)
