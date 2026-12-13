from dataclasses import replace
import pytest
from super_professeur.knowledge import SEEDS
from super_professeur.knowledge_bridges import BRIDGES,connect,overview

def test_bridge_inventory():
    docs={d.id:d for d in SEEDS}
    assert len(BRIDGES)==18
    assert len({tuple(sorted((e.left,e.right))) for e in BRIDGES})==18
    assert all(e.left in docs and e.right in docs and e.explanation and e.limitation for e in BRIDGES)
    assert overview(SEEDS)["active_bridges"]==18
    assert overview(SEEDS)["cross_domain_bridges"]>=12

def test_path_and_sources():
    r=connect(SEEDS,"math-derivative","ai-gradient-descent")
    assert r["status"]=="editorial_path" and r["interdisciplinary"]
    assert [d["id"] for d in r["concepts"]]==["math-derivative","math-gradient","ai-gradient-descent"]
    assert len(r["connections"])==2
    assert all(len(c["source_digests"])==2 and c["limitation"] for c in r["connections"])
    assert not r["scientific_inference_verified"]
    assert connect(reversed(SEEDS),"math-derivative","ai-gradient-descent")==r
    assert connect(SEEDS,"math-derivative","ai-gradient-descent",1)["status"]=="insufficient_connection"

def test_no_fabricated_path():
    assert connect(SEEDS,"econ-demand","ling-morphology")["status"]=="insufficient_connection"
    with pytest.raises(LookupError):connect(SEEDS,"missing","math-gradient")
    with pytest.raises(ValueError):connect(SEEDS,"math-gradient","math-gradient")
    with pytest.raises(ValueError):connect(SEEDS,"math-gradient","ai-gradient-descent",4)

def test_rejection_or_changed_revision_disables_bridge():
    doc=next(d for d in SEEDS if d.id=="math-gradient")
    revised=replace(doc,revision=2,body=doc.body+" Révision.")
    rejected=replace(doc,revision=2,status="rejected")
    assert connect([*SEEDS,revised],"math-gradient","ai-gradient-descent")["status"]=="insufficient_connection"
    with pytest.raises(LookupError):connect([*SEEDS,rejected],"math-gradient","ai-gradient-descent")
    with pytest.raises(ValueError):connect([*SEEDS,replace(doc,body="Conflit")],"math-gradient","ai-gradient-descent")

@pytest.mark.parametrize("left,right",[
    ("bio-photosynthesis","env-carbon"),("astro-spectrum","quant-photon"),
    ("research-falsifiability","logic-modus-tollens"),("neuro-synapse","cog-encoding"),
    ("physics-force","eng-static"),("math-chain","ai-backpropagation"),
])
def test_interdisciplinary_direct_links(left,right):
    r=connect(SEEDS,left,right)
    assert r["interdisciplinary"] and len(r["connections"])==1
    assert r["connections"][0]["limitation"]
