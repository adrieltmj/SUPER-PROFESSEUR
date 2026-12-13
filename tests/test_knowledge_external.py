from copy import deepcopy
import pytest
from super_professeur.knowledge import SEEDS
from super_professeur.knowledge_external import digest,predict,score

def fixture():
    key={"suite":"internal-smoke","answers":[{"id":"a","acceptable":["bio-dna"]},{"id":"b","acceptable":[]}]}
    sheet={"suite":"internal-smoke","declared_author":"internal fixture, not independent","answer_key_sha256":digest(key),
           "questions":[{"id":"a","query":"ADN"},{"id":"b","query":"zorbaxflurmex"}]}
    return sheet,key

def test_two_stage_protocol():
    sheet,key=fixture()
    p=predict(sheet)
    assert p["predictions"][0]["candidate"][0]=="bio-dna"
    assert p["predictions"][1]["candidate"]==[]
    assert "answers" not in p
    r=score(sheet,key,p,predictions_sha256=digest(p))
    assert r["scores"]["candidate"]["top1"]==1
    assert r["scores"]["candidate"]["negative_abstentions"]==1
    assert not r["protocol_gate"] and not r["independent_provenance_verified"]
    assert not r["blindness_verified"] and not r["automatic_promotion"]

def test_commitment_and_snapshot_guards():
    sheet,key=fixture()
    p=predict(sheet)
    changed=deepcopy(key);changed["answers"][0]["acceptable"]=["bio-cell"]
    with pytest.raises(ValueError,match="commitment"):score(sheet,changed,p,predictions_sha256=digest(p))
    with pytest.raises(ValueError,match="snapshot"):score(sheet,key,{**p,"corpus_sha256":"0"*64},predictions_sha256=digest({**p,"corpus_sha256":"0"*64}))
    with pytest.raises(ValueError,match="snapshot"):score(sheet,key,{**p,"implementation_sha256":"0"*64},predictions_sha256=digest({**p,"implementation_sha256":"0"*64}))
    with pytest.raises(ValueError,match="snapshot"):score(sheet,key,p,docs=SEEDS[:-1],predictions_sha256=digest(p))

def test_question_sheet_rejects_labels_and_duplicates():
    sheet,key=fixture()
    bad=deepcopy(sheet);bad["questions"][0]["expected"]="bio-dna"
    with pytest.raises(ValueError):predict(bad)
    bad=deepcopy(sheet);bad["questions"][1]["query"]=" adn "
    with pytest.raises(ValueError):predict(bad)

def test_prediction_ids_and_order():
    sheet,key=fixture()
    p=predict(sheet)
    bad=deepcopy(p);bad["predictions"][0]["candidate"]=["fabricated"]
    with pytest.raises(ValueError):score(sheet,key,bad,predictions_sha256=digest(bad))
    bad=deepcopy(p);bad["predictions"].reverse()
    with pytest.raises(ValueError):score(sheet,key,bad,predictions_sha256=digest(bad))


def test_frozen_predictions_detect_valid_id_substitution():
    sheet,key=fixture()
    p=predict(sheet)
    frozen=digest(p)
    changed=deepcopy(p)
    changed["predictions"][0]["candidate"]=["bio-cell"]
    with pytest.raises(ValueError,match="frozen commitment"):
        score(sheet,key,changed,predictions_sha256=frozen)
    with pytest.raises(ValueError,match="frozen commitment"):
        score(sheet,key,p,predictions_sha256="bad")

def test_strict_json_input(tmp_path):
    from super_professeur.knowledge_external import read_json
    f=tmp_path/"ambiguous.json"
    f.write_text('{"id":"a","id":"b"}',encoding="utf-8")
    with pytest.raises(ValueError,match="Duplicate JSON"):read_json(f)
    f.write_text('{"value":NaN}',encoding="utf-8")
    with pytest.raises(ValueError,match="Nonfinite"):read_json(f)
