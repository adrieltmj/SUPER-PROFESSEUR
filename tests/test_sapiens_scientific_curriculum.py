from copy import deepcopy
import pytest
from super_professeur.sapiens_scientific_curriculum import generate,validate,make_case,execute,FAMILIES
from super_professeur.genesis_certificates import checksum

@pytest.fixture(scope="module")
def corpus():
    return generate()

def test_candidate_corpus(corpus):
    report=validate(corpus)
    assert report["counts"]=={"train":384,"validation":48,"transfer":48}
    assert report["language_counts"]["train"]=={"fr":192,"en":192}
    assert report["task_families_disjoint"] and report["oracle_tool_agreement"]
    assert report["approved_training_rows"]==0
    assert not report["technical_pilot_ready"] and not report["training_performed"]
    assert not report["rights"]["training_export_authorized"]
    assert report["sha256"]==checksum({k:v for k,v in report.items() if k!="sha256"})

@pytest.mark.parametrize("family",[f for group in FAMILIES.values() for f in group])
def test_bilingual_oracle(family):
    fr,a=make_case(family,7,"fr");en,b=make_case(family,7,"en")
    assert fr!=en and a==b
    assert execute(a)==a["result"]

def test_tampered_labels_and_split_rejected(corpus):
    bad=deepcopy(corpus);bad["train"][0]["completion"]["result"]={"energy_J":"999"}
    bad["train"][0]["id"]=checksum({k:v for k,v in bad["train"][0].items() if k!="id"})
    with pytest.raises(ValueError,match="differs"):validate(bad)
    bad=deepcopy(corpus);bad["train"].append(bad["transfer"][0])
    with pytest.raises(ValueError,match="differs"):validate(bad)

def test_abstention_and_incompatible_units():
    _,missing=make_case("missing_mass",0,"fr")
    _,incompatible=make_case("incompatible_units",0,"en")
    assert execute(missing)=={"status":"insufficient_information"}
    assert execute(incompatible)=={"status":"incompatible_dimensions"}
    with pytest.raises(ValueError):execute({"tool":"arbitrary","arguments":{}})
