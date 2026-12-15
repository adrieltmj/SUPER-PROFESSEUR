import pytest
from super_professeur.prometheus_autonomous import proposal,cycle,packet,verify_packet
from super_professeur.prometheus_reading import compare
from super_professeur.prometheus_documents import Documents
from super_professeur.prometheus import LiteratureIndex
from super_professeur.prometheus_native import NativeIndex
from super_professeur.science import Publication,digest
from super_professeur.storage import Store
from super_professeur.auth import Auth
from super_professeur.main import create_app
from super_professeur.config import Settings
from fastapi.testclient import TestClient

def test_cycle(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    i=LiteratureIndex(s);n=NativeIndex(s);i.initialize();n.initialize()
    p=proposal("thermal conduction",["crossref","openalex"],2)
    assert p["maximum_connector_attempts"]==4
    with pytest.raises(ValueError):cycle(i,n,p)
    def fetch(provider,q,rows):return [Publication("10.1234/test","Thermal conduction study",2025)]
    r=cycle(i,n,p,allow_network=True,public_topics_confirmed=True,acquirer=fetch)
    assert r["new_to_top20"]==["doi:10.1234/test"] and len(r["results"][0]["sources"])==2
    assert not r["automatic_training"]
    r=cycle(i,n,p,allow_network=True,public_topics_confirmed=True,acquirer=fetch)
    assert not r["changed_in_both_top20"] and not r["new_to_top20"]

def test_packet(tmp_path):
    s=Store(str(tmp_path/"db.sqlite"));s.initialize()
    a=Auth(s,3600);a.register("student","long-test-password");a.register("other","long-test-password")
    u=a.resolve(a.login("student","long-test-password"))["id"]
    other=a.resolve(a.login("other","long-test-password"))["id"]
    d=Documents(s);d.initialize()
    def put(doi,text):return d.put(u,doi,"Study",text,"operator-owned","Author",True)
    put("10.1234/a","Methods\nthermal measurement.\nResults\nthermal conduction result.")
    put("10.1234/b","Results\nthermal conduction observation.")
    r=packet(d,u,["10.1234/a","10.1234/b"],"thermal",limit=4)
    assert r["matched_documents"]==["10.1234/a","10.1234/b"]
    assert verify_packet(d,u,r)["status"]=="source_versions_current"
    with pytest.raises(LookupError):packet(d,other,["10.1234/a","10.1234/b"],"thermal")
    tampered=r|{"evidence":[r["evidence"][0]|{"excerpt":"invented"}]}
    tampered["report_sha256"]=digest({k:v for k,v in tampered.items() if k!="report_sha256"})
    with pytest.raises(ValueError):verify_packet(d,u,tampered)
    put("10.1234/a","Updated thermal measurement")
    assert verify_packet(d,u,r)["stale_or_missing_dois"]==["10.1234/a"]

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/research/documents"
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        for doi in ("10.1234/a","10.1234/b"):
            assert c.post(root,headers=h,json={"doi":doi,"title":"Study","text":"Results\nthermal conduction","license":"operator-owned","attribution":"Author","rights_confirmed":True}).status_code==201
        data={"dois":["10.1234/a","10.1234/b"],"query":"thermal"}
        assert c.post(root+"/review-packet",json=data).status_code==401
        r=c.post(root+"/review-packet",headers=h,json=data)
        assert r.status_code==200
        assert c.post(root+"/review-packet/check",headers=h,json={"report":r.json()}).json()["status"]=="source_versions_current"
