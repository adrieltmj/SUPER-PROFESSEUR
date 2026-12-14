import pytest
from fastapi.testclient import TestClient
from super_professeur.professor_workspace_documents import compile_report
from super_professeur.logos_omega_teaching_api import create_app

def draft():
    return {"title":"Étude","author":"Auteur","sections":{"abstract":"Résumé","method":"Mesure","results":"Résultat","discussion":"","conclusion":""},"equations":[r"E=mc^2"],"references":[{"authors":"A. Exemple","title":"Article fictif","year":"2020","doi":"10.1234/example"}]}

def test_report():
    r=compile_report(draft())
    assert r["markdown"].startswith("# Étude")
    assert "## Méthode" in r["markdown"]
    assert "    E=mc^2" in r["markdown"]
    assert "10.1234/example" in r["html"]
    assert not r["references_verified"] and not r["latex_compiled"]
    assert compile_report(r["draft"])==r

def test_escaping():
    d=draft();d["title"]="<script>alert(1)</script>"
    d["sections"]["abstract"]='<img src=x onerror=alert(1)>'
    d["equations"]=[r"\input{secret}", "</pre><script>bad()</script>"]
    r=compile_report(d)
    assert "<script>" not in r["html"]
    assert "<img" not in r["html"]
    assert "&lt;script&gt;" in r["html"]
    assert "<img" not in r["markdown"]
    assert r"\input{secret}" in r["markdown"]
    assert "default-src" in r["html"]

@pytest.mark.parametrize("key,value",[("title"," "),("title","a\nb"),("author","\x00"),("equations",["a"]*13),("references",[]*0+["bad"]),("sections",{}),("title","x"*201),("title","\ud800")])
def test_invalid(key,value):
    d=draft();d[key]=value
    with pytest.raises(ValueError):compile_report(d)

@pytest.mark.parametrize("doi",["https://evil.example","javascript:alert(1)","10.1234/<script>"])
def test_invalid_doi(doi):
    d=draft();d["references"][0]["doi"]=doi
    with pytest.raises(ValueError):compile_report(d)

def test_reference_year():
    d=draft();d["references"][0]["year"]="unknown"
    with pytest.raises(ValueError):compile_report(d)

def test_extra_fields():
    d=draft();d["secret"]="unexpected"
    with pytest.raises(ValueError):compile_report(d)

def test_api():
    c=TestClient(create_app())
    assert c.post("/workspace/documents/report",json=draft()).status_code==200
    d=draft();d["extra"]=True
    assert c.post("/workspace/documents/report",json=d).status_code==422
