import io
import struct
import wave
import pytest
from PIL import Image
from fastapi.testclient import TestClient
from super_professeur.argus_advanced import normalize_wav,photo_to_pgm,neural_voice,recognize_wav,document_pages
from super_professeur.argus_local import pcm,pgm
from super_professeur.argus_coordination import equation_lesson
from super_professeur.main import create_app
from super_professeur.config import Settings

def test_wav():
    b=io.BytesIO()
    with wave.open(b,"wb") as w:
        w.setnchannels(2);w.setsampwidth(2);w.setframerate(32000)
        w.writeframes(struct.pack("<8h",2,4,6,8,10,12,14,16))
    raw,report=normalize_wav(b.getvalue())
    rate,n,samples=pcm(raw,sample_rate=16000)
    assert n==2 and struct.unpack("<2h",samples)==(5,13)
    assert report["source_channels"]==2 and report["normalized_channels"]==1
    with pytest.raises(ValueError):normalize_wav(b"bad")

def test_photo():
    for fmt in ("JPEG","PNG"):
        b=io.BytesIO()
        Image.new("RGB",(8,6),"white").save(b,format=fmt)
        data,r=photo_to_pgm(b.getvalue())
        assert pgm(data)==(8,6,b"\xff"*48)
        assert r["source_format"]==fmt and not r["metadata_exported"]
    with pytest.raises(ValueError):photo_to_pgm(b"bad")

def test_gates(tmp_path):
    with pytest.raises(ValueError):neural_voice("Bonjour",tmp_path/"out.wav","piper","voice.onnx","fr","a"*64,"b"*64)
    with pytest.raises(ValueError):recognize_wav("missing","model")
    with pytest.raises(ValueError):document_pages(["missing"])
    with pytest.raises(ValueError):equation_lesson("2x+1=5","a"*64,"image")
    r=equation_lesson("2x+1=5","a"*64,"audio",confirmed=True,language="en")
    assert r["solution"]["solution"]=="2" and r["speech"]["language"]=="en"
    assert not r["source_bytes_verified"] and not r["audio_generated"]

def test_api(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        path="/v3/athena/tutor/media-equation-lesson"
        body={"text":"2x+1=5","source_sha256":"a"*64,"source_kind":"document","confirmed":True}
        assert c.post(path,json=body).status_code==401
        u={"username":"student","password":"long-test-password"}
        assert c.post("/auth/register",json=u).status_code==201
        h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        r=c.post(path,json=body,headers=h)
        assert r.status_code==200 and r.json()["solution"]["solution"]=="2"
        assert c.post(path,json=body|{"confirmed":False},headers=h).status_code==422
