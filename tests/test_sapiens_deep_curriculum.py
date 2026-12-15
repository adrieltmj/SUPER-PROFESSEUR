import pytest
from super_professeur.sapiens_deep_curriculum import build,accepts,generate,validate,grade,export,FAMILIES

@pytest.fixture(scope="module")
def splits():
    return generate()

def test_corpus(splits):
    assert validate(splits)["counts"]=={"train":256,"validation":64,"transfer":64}
    assert {r["family"] for r in splits["train"]}.isdisjoint({r["family"] for r in splits["transfer"]})

@pytest.mark.parametrize("family",[f for fs in FAMILIES.values() for f in fs])
def test_certificates(family):
    p,a=build(family,3,4,5)
    assert accepts(family,p,a)
    assert not accepts(family,p,{})
    
def test_alternate_witness():
    p,a=build("polynomial",3,4,5)
    assert accepts("polynomial",p,{"x":"2","left_value":"25","right_value":"15"})
    assert not accepts("polynomial",p,{"x":"0","left_value":"3","right_value":"3"})

def test_invalid_proof():
    p,a=build("chain",3,4,5)
    a["steps"][0]["refs"]=[0,3]
    assert not accepts("chain",p,a)

def test_grade(splits):
    outputs=[{"id":r["id"],"answer":r["answer"]} for r in splits["transfer"]]
    assert grade("transfer",outputs)["correct"]==64
    outputs[0]["answer"]={}
    assert grade("transfer",outputs)["correct"]==63
    outputs[0]["id"]=splits["train"][0]["id"]
    with pytest.raises(ValueError):grade("transfer",outputs)

def test_export(tmp_path):
    target=tmp_path/"deep"
    assert len(export(target)["files_sha256"])==5
    with pytest.raises(FileExistsError):export(target)
