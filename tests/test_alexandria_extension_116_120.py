import pytest
from super_professeur.alexandria_extension import notes,catalog,audit,admission,install,search
from super_professeur.alexandria_index import build,search as dense
from super_professeur.knowledge import Knowledge,Document
from super_professeur.storage import Store

def test_catalog():
    r=catalog()
    assert r["original_notes"]==48 and r["new_notes"]==18
    assert r["duplicate_normalized_bodies"]==[]
    assert r["domains"]["industrie"]==6 and r["domains"]["savoir-faire"]==6
    assert search("rendement","industrie")["results"][0]["id"]=="alex-pro-efficiency"
    assert all(d.status=="unreviewed" for d in notes())

def test_admission():
    entry={"id":"test","title":"A","domain":"math","body":"Example note","source":"https://example.org/reference","license":"CC-BY-4.0","attribution":"Author","rights_confirmed":True}
    r=admission([entry],[],allow_import=True)
    assert not r["training_allowed"] and r["rights"][0]["attribution"]=="Author"
    with pytest.raises(ValueError):admission([entry|{"rights_confirmed":False}],[],allow_import=True)
    with pytest.raises(ValueError):admission([entry,entry|{"id":"other","body":"  EXAMPLE NOTE "}],[],allow_import=True)
    with pytest.raises(ValueError):admission([entry],[])
    assert audit([Document("x","A","math","Example note","https://example.org"),Document("y","B","math","EXAMPLE NOTE","https://example.org")])["duplicate_normalized_bodies"]==[["x","y"]]

def test_index(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize();k=Knowledge(s);k.initialize()
    install(k,allow_import=True)
    assert len(k.latest())==58
    def encoder(texts):return [[1.,0.] if "rendement" in t.lower() else [0.,1.] for t in texts]
    p=tmp_path/"index.json";fp="a"*64
    with pytest.raises(ValueError):build(k,encoder,fp,p)
    assert build(k,encoder,fp,p,allow_compute=True)["passages"]==58
    r=dense(k,encoder,fp,p,"rendement",allow_compute=True)
    assert r["results"][0]["id"]=="alex-pro-efficiency"
    assert not r["results"][0]["eligible_as_verified_teaching"]
    with pytest.raises(ValueError):dense(k,encoder,"b"*64,p,"rendement",allow_compute=True)
    k.add([Document("new","New","math","New document","https://example.org")])
    with pytest.raises(ValueError,match="Stale index"):dense(k,encoder,fp,p,"rendement",allow_compute=True)
