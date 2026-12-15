import pytest
from super_professeur.prometheus_research_plan import prepare,run,metadata_review
from super_professeur.prometheus import LiteratureIndex
from super_professeur.prometheus_native import NativeIndex
from super_professeur.prometheus_documents import Documents
from super_professeur.prometheus_reading import dossier,measurements,compare
from super_professeur.storage import Store
from super_professeur.auth import Auth
from super_professeur.science import Publication

def test_research_plan(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    a=LiteratureIndex(s);a.initialize();b=NativeIndex(s);b.initialize()
    proposal=prepare("thermal transfer",["thermal transfer"],["crossref","datacite"],2)
    calls=[]
    def acquire(p,q,n):
        calls.append(p)
        return [Publication("10.1234/example","Thermal transfer",2020 if p=="crossref" else 2021)]
    with pytest.raises(ValueError):run(a,b,proposal,acquirer=acquire)
    assert not calls
    with pytest.raises(ValueError):run(a,b,proposal|{"rows":3},allow_network=True,public_topics_confirmed=True,acquirer=acquire)
    r=run(a,b,proposal,allow_network=True,public_topics_confirmed=True,acquirer=acquire)
    assert r["attempts"]==2 and calls==["crossref","datacite"]
    found=metadata_review(a,"thermal")["results"][0]
    assert found["year_disagreement"] and found["independent_publications"]==1

def test_reading(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    d=Documents(s);d.initialize();auth=Auth(s,3600)
    auth.register("reader","long-test-password")
    owner=auth.resolve(auth.login("reader","long-test-password"))["id"]
    auth.register("other","long-test-password")
    other=auth.resolve(auth.login("other","long-test-password"))["id"]
    text="Methods\nThermal test.\nResults\nlength = 1 ± 0.1 m\nLimitations\nThermal model only."
    d.put(owner,"10.1234/left","Left",text,"operator-owned","Author",True)
    d.put(owner,"10.1234/right","Right","Results\nlength = 140 ± 5 cm","operator-owned","Author",True)
    r=dossier(d,owner,"10.1234/left","thermal")
    assert set(r["sections_matched"])=={"methods","limitations"}
    assert all(text[e["start"]:e["end"]]==e["excerpt"] for e in r["evidence"])
    a=measurements(d,owner,"10.1234/left")["measurements"][0]
    b=measurements(d,owner,"10.1234/right")["measurements"][0]
    r=compare(d,owner,"10.1234/left","10.1234/right",a["start"],b["start"])
    assert r["status"]=="disjoint_declared_intervals" and not r["contradiction_verified"]
    with pytest.raises(LookupError):dossier(d,other,"10.1234/left","thermal")
