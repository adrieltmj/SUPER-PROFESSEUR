import hashlib
import json
import struct
import zlib
import pytest
from super_professeur.logos_link import encode, decode, record_id, MAGIC, MAX_RAW

def sample():
    return {"k":"K","d":"physics","t":"Ec = 0.5*m*v²","s":"original illustrative example","l":"fr"}

def test_round_trip_and_deduplication():
    r=sample()
    packet=encode([r,r])
    assert packet==encode([dict(reversed(list(r.items())))])
    assert decode(packet)==[{"id":record_id(r),"record":r,"status":"quarantined","training_eligible":False}]

def test_untrusted_validation():
    for changes in ({"k":"X"},{"s":""},{"t":"x"*8193},{"status":"approved"}):
        with pytest.raises(ValueError):
            encode([{**sample(),**changes}])

def test_integrity_and_bounds():
    p=encode([sample()])
    for bad in (p[:-1],p+b"x",p[:8]+b"0"*32+p[40:],
                MAGIC+struct.pack(">I",MAX_RAW+1)+p[8:]):
        with pytest.raises(ValueError):
            decode(bad)

def test_compression_bomb_rejected():
    raw=b"x"*1000000
    p=MAGIC+struct.pack(">I",100)+hashlib.sha256(raw).digest()+zlib.compress(raw)
    with pytest.raises(ValueError):
        decode(p)

def test_noncanonical_duplicate_json_rejected():
    raw=json.dumps([sample(),sample()],ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
    p=MAGIC+struct.pack(">I",len(raw))+hashlib.sha256(raw).digest()+zlib.compress(raw)
    with pytest.raises(ValueError):
        decode(p)

def test_repeated_metadata_compresses():
    records=[{**sample(),"t":f"Exercise {i}: calculate kinetic energy from mass and speed"} for i in range(100)]
    wire=encode(records)
    raw=json.dumps(records,ensure_ascii=False,separators=(",",":")).encode()
    assert len(wire)<len(raw)
    assert len(decode(wire))==100
