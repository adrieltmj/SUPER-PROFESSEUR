import pytest
from super_professeur.sapiens_v4_model_preflight import check_encoding

class Tokenizer:
    eos_token_id=2
    def apply_chat_template(self,*args,**kwargs):return [4,5]
    def encode(self,text,**kwargs):return [7] if text else []

def test_encoding_preflight():
    rows=[{"prompt":"Example","chosen":"YES"},{"prompt":"Example 2","chosen":"NO"}]
    assert check_encoding(Tokenizer(),rows)=={"positive_examples":2,"negative_examples":0,"encoded_examples":2,"max_encoded_tokens":4}

def test_missing_target():
    with pytest.raises(ValueError):check_encoding(Tokenizer(),[{"prompt":"Example","chosen":""}])
