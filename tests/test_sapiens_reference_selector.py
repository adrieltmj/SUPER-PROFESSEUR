from dataclasses import replace
import pytest
from super_professeur.knowledge import SEEDS
from super_professeur.sapiens_reference_selector import choose,ReferenceSelector

def test_order_invariant_and_ties():
    a=choose({"a":.9,"b":.7})
    assert a==choose({"b":.7,"a":.9})
    assert a["selected_id"]=="a" and not a["scientific_truth_verified"]
    assert choose({"a":.9,"b":.9})["selected_id"] is None
    assert choose({"a":.9000001,"b":.9})["status"]=="ambiguous_reference"
    assert choose({"a":.9,"b":.89},.02)["selected_id"] is None

@pytest.mark.parametrize("scores",[{},{"a":1},{"a":float("nan"),"b":0},{"a":2,"b":0},{"a":True,"b":0}])
def test_invalid_scores(scores):
    with pytest.raises(ValueError):choose(scores)

def test_candidate_revision_and_real_matrix_contract():
    torch=pytest.importorskip("torch")
    first,second=SEEDS[:2]
    class FakeEncoder:
        def encode(self,texts,prefix):
            if prefix=="passage: ":
                return torch.tensor([[1.,0.] if t==first.body else [0.,1.] for t in texts])
            return torch.tensor([[1.,0.] for _ in texts])
    selector=ReferenceSelector([first,second],FakeEncoder())
    r=selector.select("Question",[second.id,first.id])
    assert r["selected_id"]==first.id
    assert r==selector.select("Question",[first.id,second.id])
    assert {d["sha256"] for d in r["references"]}=={first.digest,second.digest}
    with pytest.raises(ValueError):selector.select("Question",[first.id,first.id])
    with pytest.raises(LookupError):selector.select("Question",[first.id,"missing"])
    rejected=replace(first,revision=2,status="rejected")
    guarded=ReferenceSelector([first,second,rejected],FakeEncoder())
    with pytest.raises(LookupError):guarded.select("Question",[first.id,second.id])
