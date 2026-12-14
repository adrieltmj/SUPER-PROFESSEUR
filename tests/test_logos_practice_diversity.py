import pytest
from fastapi.testclient import TestClient
from super_professeur.logos_omega_teaching_api import create_app, _bank

client = TestClient(create_app())
BASE = {"query":"arithmetic mean","language":"en","level":2,"examples":3}

def request(**overrides):
    r=client.post("/lesson",json={**BASE,**overrides})
    assert r.status_code==200
    return r.json()

def ids(data):
    return [r["id"] for r in data["lessons"]]

def keys(data):
    return {_bank()[i]["canonical_problem_id"] for i in ids(data)}


def test_distinct_batches_and_repeatable_default():
    first=request()
    second=request(exclude_ids=ids(first))
    third=request(exclude_ids=ids(first)+ids(second))
    assert len(ids(first))==len(ids(second))==len(ids(third))==3
    assert not keys(first)&keys(second)
    assert not keys(third)&(keys(first)|keys(second))
    assert ids(request())==ids(first)
    assert ids(request(exclude_ids=ids(first)))==ids(second)
    for row in second["lessons"]:
        assert set(row)=={"id","question","prerequisites","hint"}


def test_bilingual_history_excludes_same_mathematical_problems():
    first=request()
    fr=request(query="moyenne arithmétique",language="fr",exclude_ids=ids(first))
    assert len(ids(fr))==3 and not keys(fr)&keys(first)


@pytest.mark.parametrize("history", [["bad"],["0"*64],["0"*64]*1201])
def test_invalid_history(history):
    assert client.post("/lesson",json={**BASE,"exclude_ids":history}).status_code==422


def test_duplicate_history_rejected():
    i=ids(request())[0]
    assert client.post("/lesson",json={**BASE,"exclude_ids":[i,i]}).status_code==422


def test_exhaustion_and_partial_batch():
    rows=[r for r in _bank().values() if r["topic"]=="mean" and r["level"]==2 and r["language"]=="en"]
    assert 3<len(rows)<=1200
    history=[r["id"] for r in rows]
    last=request(exclude_ids=history[:-1])
    assert ids(last)==history[-1:]
    empty=request(exclude_ids=history)
    assert empty["status"]=="practice_exhausted" and empty["lessons"]==[]
    assert ids(request())
