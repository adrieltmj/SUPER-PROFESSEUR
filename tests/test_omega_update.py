import hashlib
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from super_professeur.omega_update import validate,verify

def test_update_verifier(tmp_path):
    p=tmp_path/"candidate.zip";p.write_bytes(b"candidate")
    m={"schema":"omega-release-v1","version":"0.31.0","platform":"linux","filename":p.name,"bytes":9,"sha256":hashlib.sha256(b"candidate").hexdigest(),"commit":"a"*40}
    key=Ed25519PrivateKey.generate();pub=key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw);sig=key.sign(validate(m))
    def check(**kw):
        args={"installed_version":"0.30.0","platform":"linux"}|kw
        return verify(m,sig,pub,p,**args)
    assert check()["installed"] is False
    for kw in ({"installed_version":"0.31.0"},{"platform":"windows"}):
        with pytest.raises(ValueError):check(**kw)
    with pytest.raises(ValueError):verify(m,b"0"*64,pub,p,installed_version="0.30.0",platform="linux")
    p.write_bytes(b"tampered!")
    with pytest.raises(ValueError):check()
    with pytest.raises(ValueError):validate(m|{"filename":"../candidate.zip"})
