import json
import pytest
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings
from super_professeur.storage import Store
from super_professeur.auth import Auth,AuthError
from super_professeur.aegis_encrypted_backup import encrypt,decrypt_restore
from super_professeur.genesis_design import design,register
from super_professeur.genesis_compact import compact_register,compact_compare,compact_reproduce

def test_encrypted_backup(tmp_path):
    db=tmp_path/"db.sqlite";store=Store(str(db));store.initialize()
    auth=Auth(store,3600);auth.register("student","long-test-password")
    token=auth.login("student","long-test-password")
    src=tmp_path/"encrypted.sp";key=b"x"*32
    r=encrypt(db,src,key)
    assert r["encrypted"] and b"SQLite format 3" not in src.read_bytes()
    target=tmp_path/"restore.sqlite"
    with pytest.raises(ValueError):decrypt_restore(src,target,b"y"*32)
    assert not target.exists()
    corrupt=tmp_path/"bad.sp";data=bytearray(src.read_bytes());data[-1]^=1;corrupt.write_bytes(data)
    with pytest.raises(ValueError):decrypt_restore(corrupt,target,key)
    assert not target.exists()
    r=decrypt_restore(src,target,key)
    assert r["sessions_revoked"] and r["encrypted_source_authenticated"]
    a=Auth(Store(str(target)),3600)
    with pytest.raises(AuthError):a.resolve(token)
    assert a.login("student","long-test-password")
    with pytest.raises(FileExistsError):encrypt(db,src,key)

def inputs():
    return {"area":"1","delta_t":"20","max_heat":"100","max_thickness":"1","max_cost":"100",
            "materials":[{"id":"material_"+str(i)+"_"+"x"*20,"conductivity":"1/10","thickness":"1/10","cost_per_m2":str(i+1)} for i in range(12)]}

def test_compact():
    d=design(**inputs());assert d["evaluated_candidates"]==90
    c=compact_register(inputs(),d["report_sha256"],["10","20"])
    assert len(json.dumps(c).encode())<16384
    assert c["commitment_sha256"]==register(d,["10","20"])["commitment_sha256"]
    obs=[{"delta_t":x,"heat_W":y} for x,y in zip(c["temperature_differences"],c["predictions_W"])]
    r=compact_compare(c,obs)
    assert r["mean_squared_error_W2"]=="0"
    result=compact_reproduce(c,obs,r["report_sha256"],c["predictions_W"],"reviewer")
    assert result["external_predictions_match"] and not result["physical_validation"]
    with pytest.raises(ValueError):compact_compare(c|{"tolerance":"1"},obs)

def test_compact_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        path="/v3/genesis/invention/layers/compact"
        d=design(**inputs());body={"inputs":inputs(),"design_sha256":d["report_sha256"],"temperature_differences":["10","20"]}
        r=c.post(path+"/register",json=body,headers=h)
        assert r.status_code==200
        reg=r.json();obs=[{"delta_t":x,"heat_W":y} for x,y in zip(reg["temperature_differences"],reg["predictions_W"])]
        assert c.post(path+"/compare",json={"registration":reg,"observations":obs},headers=h).json()["mean_squared_error_W2"]=="0"
