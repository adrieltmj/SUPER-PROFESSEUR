import pytest
from super_professeur.prometheus_vectors import features,compare,rank
from super_professeur.prometheus_documents import Documents
from super_professeur.prometheus_pdf import extract_pdf
from super_professeur.storage import Store
from super_professeur.auth import Auth

def test_bilingual():
    assert features("Énergie cinétique")==features("kinetic energy")
    assert compare("Énergie cinétique","kinetic energy")["similarity"]==1
    assert compare("energy","botany")["similarity"]==0
    assert not compare("energy","energy")["agreement_verified"]

def test_rank():
    items=[{"doi":"a","start":0,"excerpt":"kinetic energy"},{"doi":"b","start":0,"excerpt":"botany"}]
    assert rank("énergie cinétique",items)[0]["doi"]=="a"
    assert rank("unknown",items)==[]

def test_private_vector(tmp_path):
    store=Store(str(tmp_path/"private.db"));store.initialize()
    auth=Auth(store,3600)
    ids=[]
    for name in ("reader1","reader2"):
        auth.register(name,"long-test-password")
        ids.append(auth.resolve(auth.login(name,"long-test-password"))["id"])
    docs=Documents(store);docs.initialize()
    for owner,doi,text in [(ids[0],"10.1234/abc","kinetic energy"),(ids[0],"10.1234/def","énergie cinétique"),(ids[1],"10.1234/ghi","kinetic energy")]:
        docs.put(owner,doi,"Test",text,"CC0-1.0","Author",True)
    assert {r["doi"] for r in docs.vector_search(ids[0],"energy")}=={"10.1234/abc","10.1234/def"}
    assert docs.compare(ids[0],"10.1234/abc","10.1234/def")["similarity"]==1
    with pytest.raises(LookupError):
        docs.compare(ids[0],"10.1234/abc","10.1234/ghi")
    docs.delete(ids[0],"10.1234/abc")
    assert len(docs.vector_search(ids[0],"energy"))==1

def test_pdf_requires_rights(tmp_path):
    with pytest.raises(ValueError):
        extract_pdf(tmp_path/"missing.pdf")

def test_pdf_invalid(tmp_path,monkeypatch):
    import super_professeur.prometheus_pdf as pdf
    path=tmp_path/"bad.pdf";path.write_bytes(b"not a pdf")
    monkeypatch.setattr(pdf.sys,"platform","linux")
    monkeypatch.setattr(pdf.os.path,"isfile",lambda _:True)
    with pytest.raises(ValueError):
        extract_pdf(path,rights_confirmed=True)

def test_pdf_worker_result(tmp_path,monkeypatch):
    import super_professeur.prometheus_pdf as pdf
    from pathlib import Path
    path=tmp_path/"sample.pdf";path.write_bytes(b"%PDF-1.7 mock")
    monkeypatch.setattr(pdf.sys,"platform","linux")
    monkeypatch.setattr(pdf.os.path,"isfile",lambda _:True)
    def fake(args,**kwargs):
        assert kwargs["timeout"]==12 and kwargs["check"]
        assert args[-3]=="UTF-8"
        Path(args[-1]).write_text("Energy",encoding="utf-8")
    monkeypatch.setattr(pdf.subprocess,"run",fake)
    r=extract_pdf(path,rights_confirmed=True)
    assert r["text"]=="Energy" and not r["complete_document_verified"]
