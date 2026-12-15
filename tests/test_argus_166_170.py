import pytest
from super_professeur.argus_scientific import equation,equation_from_image,digitize,frame_dossier
from super_professeur.argus_qualification import evaluate
from super_professeur.main import create_app
from super_professeur.config import Settings
from fastapi.testclient import TestClient

def image(tmp_path):
    p=tmp_path/"plot.pgm"
    p.write_bytes(b"P5\n3 3\n255\n"+bytes([255,255,0,255,0,255,0,255,255]))
    return p

def test_equation(tmp_path):
    r=equation_from_image(image(tmp_path),"2x + 3 = 7",confirmed=True)
    assert r["solution"]["solution"]=="2" and r["image_bytes_verified"]
    assert equation("-x = -2","a"*64,confirmed=True)["solution"]["solution"]=="2"
    with pytest.raises(ValueError):equation("2x+3=7","a"*64)
    with pytest.raises(ValueError):equation("x**2=4","a"*64,confirmed=True)

def test_plot(tmp_path):
    p=image(tmp_path)
    r=digitize(p,[0,0,2,2],"0","2","0","2",[0,1,2],allow_compute=True)
    assert [(v["x"],v["y"]) for v in r["points"]]==[("0","0"),("1","1"),("2","2")]
    p.write_bytes(b"P5\n2 3\n255\n"+bytes([0,255,255,255,0,255]))
    r=digitize(p,[0,0,1,2],"0","1","0","2",[0,1],allow_compute=True)
    assert [v["status"] for v in r["points"]]==["ambiguous","missing"]

def test_video_dossier(tmp_path):
    p=image(tmp_path)
    frames=[{"timestamp_ms":0,"path":str(p)},{"timestamp_ms":1000,"path":str(p)}]
    captions=[{"start_ms":0,"end_ms":1000,"text":"Introduction"},{"start_ms":1000,"end_ms":2000,"text":"Exercise"}]
    r=frame_dossier(frames,captions,allow_compute=True)
    assert r["frames"][0]["captions"]==["Introduction"] and r["frames"][1]["captions"]==["Exercise"]
    assert not r["video_container_decoded"] and "path" not in r["frames"][0]
    with pytest.raises(ValueError):frame_dossier(frames[::-1],captions,allow_compute=True)

def test_accuracy():
    r=evaluate([{"id":"a","kind":"asr","expected":"bonjour monde","actual":"bonjour"},
                {"id":"b","kind":"plot","expected":"2","actual":None},
                {"id":"c","kind":"equation","expected":"2","actual":"2/1"}])
    assert r["groups"]["asr"]["word_error_rate"]=="1/2"
    assert r["groups"]["plot"]["abstained"]==1 and r["groups"]["equation"]["exact"]==1
    assert not r["multimodal_accuracy_certified"]

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/athena/tutor/photo-equation";body={"text":"2x+3=7","image_sha256":"a"*64,"confirmed":True}
        assert c.post(path,json=body).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        assert c.post(path,json=body,headers=h).json()["solution"]["solution"]=="2"
        assert c.post(path,json=body|{"confirmed":False},headers=h).status_code==422
