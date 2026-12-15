import pytest
from super_professeur.alexandria_foundations import notes,manifest,install,search
from super_professeur.storage import Store
from super_professeur.knowledge import Knowledge

def test_notes():
    r=manifest()
    assert r["notes"]==30
    assert set(r["domains"].values())=={6}
    assert all(d.status=="unreviewed" and d.revision==1 for d in notes())
    assert r==manifest() and not r["independent_review_completed"]

def test_import(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    k=Knowledge(s);k.initialize()
    with pytest.raises(ValueError):install(k)
    assert len(k.latest())==10
    install(k,allow_import=True);install(k,allow_import=True)
    assert len(k.latest())==40
    assert not k.search("discriminant",teaching=True)
    assert k.search("discriminant",teaching=False)[0].id=="alex-quadratic"

def test_search():
    r=search("photosynthèse","biologie")
    assert r["results"][0]["id"]=="alex-photosynthesis"
    assert not r["results"][0]["eligible_as_verified_teaching"]
    assert not search("photosynthèse","mathématiques")["results"]
