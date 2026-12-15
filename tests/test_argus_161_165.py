import asyncio
import io
import wave
import pytest
from super_professeur.argus_local import pcm,pgm,inspect_image,recognize,synthesize,ocr
from super_professeur.argus_dialogue import turn

def test_pcm():
    b=io.BytesIO()
    with wave.open(b,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b"\0\0"*16000)
    r,n,data=pcm(b.getvalue(),sample_rate=16000)
    assert (r,n,len(data))==(16000,16000,32000)
    with pytest.raises(ValueError):pcm(b.getvalue(),sample_rate=8000)
    with pytest.raises(ValueError):pcm(b"broken")

def test_image(tmp_path):
    p=tmp_path/"test.pgm";p.write_bytes(b"P5\n2 2\n255\n"+bytes([255,0,128,64]))
    r=inspect_image(p)
    assert r["dark_fraction"]==0.5 and r["dark_bounding_box_xyxy"]==[1,0,1,1]
    assert sum(r["histogram"])==4 and not r["semantic_understanding_performed"]
    with pytest.raises(ValueError):pgm(b"P5\n2 2\n255\n"+bytes([0]))

def test_gates(tmp_path):
    with pytest.raises(ValueError):recognize(tmp_path/"a.wav",tmp_path)
    with pytest.raises(ValueError):synthesize("bonjour",tmp_path/"out.wav")
    with pytest.raises(ValueError):ocr(tmp_path/"a.pgm")
    assert not (tmp_path/"out.wav").exists()

def test_dialogue():
    inputs={"mass":"2","velocity":"3"}
    r=asyncio.run(turn("indice","kinetic_energy",inputs,confirmed=True))
    assert r["tutor"]["answer"] is None
    r=asyncio.run(turn("montre la solution","kinetic_energy",inputs,confirmed=True))
    assert r["mode"]=="worked_example" and r["tutor"]["answer"] is not None
    assert asyncio.run(turn("inconnu","kinetic_energy",inputs,confirmed=True))["status"]=="clarification_required"
    with pytest.raises(ValueError):asyncio.run(turn("indice","kinetic_energy",inputs))
