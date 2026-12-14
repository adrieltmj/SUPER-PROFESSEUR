import asyncio
import pytest
from super_professeur.logos_v3_provider import VerifiedV3
from super_professeur.contracts import ModelRequest
from super_professeur.providers import ProviderError

def test_load_requires_permission(tmp_path):
    with pytest.raises(ValueError,match="authorization"):
        VerifiedV3.load(tmp_path/"missing")

def test_load_rejects_missing_pinned_adapter_before_gpu(tmp_path):
    with pytest.raises(ValueError,match="directory"):
        VerifiedV3.load(tmp_path/"missing",confirm=True)

def test_request_bounds_and_busy_model():
    p=VerifiedV3(model=None,tokenizer=None,torch=None)
    for req in (ModelRequest("x"*1025),ModelRequest("x",385)):
        with pytest.raises(ProviderError,match="limits"):
            asyncio.run(p.generate(req))
    with p._lock:
        with pytest.raises(ProviderError,match="busy"):
            asyncio.run(p.generate(ModelRequest("x",1)))
    assert not p._lock.locked()
