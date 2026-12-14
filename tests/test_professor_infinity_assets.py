import gzip
import subprocess
import sys
import pytest
from fastapi.testclient import TestClient
from super_professeur import professor_infinity_assets as assets
from super_professeur.logos_omega_teaching_api import create_app

@pytest.mark.parametrize("header,expected",[
    (None,"identity"),("","identity"),("gzip","gzip"),("br","identity"),
    ("GZIP","gzip"),("gzip;q=0","identity"),("gzip;q=0.3","identity"),
    ("gzip;q=0.3, identity;q=0.1","gzip"),
    ("gzip;q=0, identity;q=0",None),("*;q=0",None),
    ("*;q=1","gzip"),("gzip;q=NaN","identity"),
    ("gzip;q=2","identity"),("gzip;q=1,gzip;q=0","identity"),
    ("identity;q=0,gzip;q=.1","gzip")])
def test_encoding(header,expected):
    assert assets.encoding(header)==expected

@pytest.mark.parametrize("path",["/","/atelier.css","/atelier.js","/workspace","/workspace.css","/workspace.js"])
def test_public_asset_roundtrip(path):
    c=TestClient(create_app(offline=True))
    plain=c.get(path,headers={"Accept-Encoding":"identity"})
    zipped=c.get(path,headers={"Accept-Encoding":"gzip"})
    assert plain.status_code==zipped.status_code==200
    assert zipped.content==plain.content
    assert zipped.headers["content-encoding"]=="gzip"
    assert "content-encoding" not in plain.headers
    assert int(zipped.headers["content-length"])<int(plain.headers["content-length"])
    for response in (plain,zipped):
        assert response.headers["vary"]=="Accept-Encoding"
        assert response.headers["cache-control"]=="no-store"
        assert "default-src 'none'" in response.headers["content-security-policy"]
        assert response.headers["x-content-type-options"]=="nosniff"
    assert c.get(path,headers={"Accept-Encoding":"gzip;q=0,identity;q=0"}).status_code==406

def test_compression_is_static_only():
    c=TestClient(create_app(offline=True))
    r=c.post("/workspace/calculate",headers={"Accept-Encoding":"gzip"},
             json={"left":"1","operation":"add","right":"2"})
    assert r.status_code==200 and r.json()["value"]=="3"
    assert "content-encoding" not in r.headers

def test_compressed_asset_cache_and_sizes():
    for name,sizes in assets.asset_sizes().items():
        assert sizes["gzip_bytes"]<sizes["raw_bytes"]
        assert gzip.decompress(assets._compressed(name))==assets._raw(name)[0]
    assert assets._compressed.cache_info().currsize<=6

def test_workspace_ui_import_is_deferred():
    code=("import sys; import super_professeur.logos_omega_teaching_api; "
          "assert 'super_professeur.professor_workspace_ui' not in sys.modules")
    subprocess.run([sys.executable,"-c",code],check=True,timeout=30)
