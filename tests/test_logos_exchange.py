import json
import pytest
from super_professeur.logos_link import encode,decode
from super_professeur.logos_teacher import pack_curriculum,verified_examples
from super_professeur.logos_adaptive import plan
from super_professeur.logos_exchange import make_request,read_request,answer_request,accept_response

def test_round_trip_matches_adaptive_plan():
    probes=verified_examples(pack_curriculum()["validation"],"validation")
    predictions={r["id"]:("wrong" if r["topic"]=="mean" else r["expected"]) for r in probes}
    request=make_request(predictions,32)
    assert sum(read_request(request).values())==32
    response=answer_request(request)
    result=accept_response(request,response)
    assert result["accepted"]==32
    assert result["rows"]==plan(predictions,32)["selected"]
    assert not result["training_performed"]
    assert all(r["split"]=="train" for r in result["rows"])

def test_no_raw_answers_in_request():
    request=make_request({})
    for item in decode(request):
        r=item["record"]
        assert r["k"]=="Q"
        assert set(json.loads(r["t"]))=={"correct","wrong","missing","count"}

def test_invalid_count_and_unknown_kind():
    records=[x["record"] for x in decode(make_request({}))]
    p=json.loads(records[0]["t"])
    p["count"]=25
    records[0]["t"]=json.dumps(p,sort_keys=True,separators=(",",":"))
    with pytest.raises(ValueError):
        read_request(encode(records))
    with pytest.raises(ValueError):
        read_request(pack_curriculum()["train"])

def test_reject_mismatched_and_held_out_response():
    request=make_request({},32)
    response=answer_request(request)
    with pytest.raises(ValueError):
        accept_response(make_request({},16),response)
    with pytest.raises(ValueError):
        accept_response(request,{**response,"lesson_packet":pack_curriculum()["transfer"]})
    with pytest.raises(ValueError):
        accept_response(request,{**response,"lesson_packet":pack_curriculum()["train"]})
    with pytest.raises(ValueError):
        accept_response(request,{**response,"request_sha256":"0"*64})

def test_budget_edges():
    for n in (8,192):
        request=make_request({},n)
        assert accept_response(request,answer_request(request))["accepted"]==n
