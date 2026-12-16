import pytest
from super_professeur.sapiens_v5_runner import batch_keys,feedback_rows,unpack_source,prepare
from super_professeur.sapiens_v5_adaptive import AdaptiveSchedule
from super_professeur.sapiens_v5_generalization import corrective_corpus
from super_professeur.sapiens_v5_retention import anchors

def test_batch_contract():
    fresh=corrective_corpus();sources={**anchors(),"corrective":fresh}
    lookup={(s,r["id"]):r for s,rows in sources.items() for r in rows}
    plan=AdaptiveSchedule(fresh)
    raw=plan.next_block()
    keys=batch_keys(raw,set(lookup),set())
    rows=feedback_rows(keys,lookup)
    assert len(rows)==92 and all(r["language"]==("en" if i%2==0 else "fr") for i,r in enumerate(rows))
    with pytest.raises(ValueError):batch_keys(raw,set(lookup),set(keys[0]))
    raw[0]=raw[1]
    with pytest.raises(ValueError):batch_keys(raw,set(lookup),set())

def test_source_archive_refusal(tmp_path):
    file=tmp_path/"bad.zip";file.write_bytes(b"unverified")
    with pytest.raises(ValueError):unpack_source(file,tmp_path)

def test_fake_tokenizer_contract():
    class Tokenizer:
        eos_token_id=2
        def apply_chat_template(self,*a,**kw):return [1,3]
        def encode(self,*a,**kw):return [4]
    pos,neg,info=prepare(Tokenizer(),{**anchors(),"corrective":corrective_corpus()})
    assert len(pos)==736 and info["max_tokens"]==4
    assert neg and info["negatives"]==len(neg)
