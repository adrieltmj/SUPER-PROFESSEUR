import hashlib
import json
import pytest
from super_professeur.logos_sft_engine import encode_example, train

RECORD={"messages":[{"role":"user","content":"2+2?"},{"role":"assistant","content":"4"}]}

class Tokenizer:
    def apply_chat_template(self,messages,tokenize,add_generation_prompt):
        return [1,2,3] if add_generation_prompt else [1,2,3,4,5]

def test_assistant_only_mask():
    ids,labels=encode_example(Tokenizer(),RECORD,32)
    assert ids==[1,2,3,4,5]
    assert labels==[-100,-100,-100,4,5]

def test_no_silent_truncation():
    with pytest.raises(ValueError):
        encode_example(Tokenizer(),RECORD,4)

def test_permission():
    with pytest.raises(PermissionError):
        train("missing","missing","missing",expected_sha256="x")

def test_checksum(tmp_path):
    base=tmp_path/"base"
    base.mkdir()
    data=tmp_path/"data.json"
    data.write_text(json.dumps([RECORD]))
    with pytest.raises(ValueError,match="checksum"):
        train(base,data,tmp_path/"candidate",expected_sha256="wrong",steps=1,allow_training=True)

def test_protect_base(tmp_path):
    base=tmp_path/"base"
    base.mkdir()
    with pytest.raises(ValueError,match="separate"):
        train(base,"missing",base,expected_sha256="x",allow_training=True)

def test_insufficient_records(tmp_path):
    base=tmp_path/"base"
    base.mkdir()
    data=tmp_path/"data.json"
    raw=json.dumps([RECORD]).encode()
    data.write_bytes(raw)
    with pytest.raises(ValueError,match="corpus"):
        train(base,data,tmp_path/"candidate",expected_sha256=hashlib.sha256(raw).hexdigest(),steps=2,allow_training=True)
