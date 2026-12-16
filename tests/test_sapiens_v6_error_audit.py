import json
import struct
import pytest
from super_professeur.sapiens_v6_error_audit import tensor_fingerprints,concentration,buckets

def raw(value,offsets=(0,4)):
    header=json.dumps({"x":{"dtype":"F32","shape":[1],"data_offsets":offsets}}).encode()
    return struct.pack("<Q",len(header))+header+struct.pack("<f",value)

def test_tensor_bytes():
    assert tensor_fingerprints(raw(1))==tensor_fingerprints(raw(1))
    assert tensor_fingerprints(raw(1))!=tensor_fingerprints(raw(2))
    with pytest.raises(ValueError):tensor_fingerprints(raw(1,(1,5)))

def test_concentration():
    r=concentration(["N1*N2","N1*N2","YES"])
    assert r["top_count"]==2 and r["multiplication_only_count"]==2 and r["distinct"]==2

def test_unknown_failures():
    rows=[{"id":"a","stratum":"direct","language":"fr","kind":"exact","expected":"UNKNOWN"}]
    obs=[{"id":"a","completed":True,"output":"YES"}]
    r=buckets(rows,obs,{"a":False},development=True)[0]
    assert r["unknown_total"]==1 and r["unknown_correct"]==0
    obs[0]["id"]="wrong"
    with pytest.raises(ValueError):buckets(rows,obs,{"a":False},development=True)
