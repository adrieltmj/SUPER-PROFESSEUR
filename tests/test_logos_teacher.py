import json
from fractions import Fraction
import pytest
from super_professeur.logos_link import encode, decode
from super_professeur.logos_teacher import curriculum, pack_curriculum, verified_examples, manifest

def test_curriculum_and_split_isolation():
    splits=curriculum()
    assert {k:len(v) for k,v in splits.items()}=={"train":192,"validation":48,"transfer":48}
    seen=set()
    prompts=set()
    for split, rows in splits.items():
        identities={(r["topic"],r["n"]) for r in rows}
        assert not seen & identities
        seen |= identities
        current={r['prompt'] for r in rows}
        assert len(current)==len(rows)
        assert not prompts & current
        prompts |= current
        for r in rows:
            a,b=r["n"]+2,r["n"]%7+2
            expected={"fraction_addition":str(Fraction(1,a)+Fraction(1,a+1)),
                      "linear_equation":str(r["n"]+5),
                      "kinetic_energy":str(Fraction(a*b*b,2))+" J",
                      "mean":str(Fraction(2*a+2*b+1,3))}[r["topic"]]
            assert r["expected"]==expected
            assert r["chosen"].endswith(expected)

def test_transfer_and_quarantine():
    for split,packet in pack_curriculum().items():
        assert all(not r["training_eligible"] for r in decode(packet))
        rows=verified_examples(packet,split)
        assert all(r["training_eligible"]==(split=="train") for r in rows)
        assert len({r["id"] for r in rows})==len(rows)
    with pytest.raises(ValueError):
        verified_examples(pack_curriculum()["transfer"],"train")

def test_modified_answer_or_metadata_rejected():
    packet=pack_curriculum()["train"]
    original=decode(packet)[0]["record"]
    row=json.loads(original["t"])
    row["chosen"]="Invented answer"
    for r in ({**original,"t":json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))},
              {**original,"s":"unverified source"}):
        with pytest.raises(ValueError):
            verified_examples(encode([r]),"train")

def test_deterministic_manifest():
    assert manifest()==manifest()
    assert sum(x["examples"] for x in manifest().values())==288
    assert all(x["packet_bytes"]<x["expanded_examples_bytes"] for x in manifest().values())

def test_export(tmp_path):
    import hashlib
    from super_professeur.logos_export import export
    root=tmp_path/"new"
    report=export(root)
    assert report["train"]["rows"]==192
    assert report["validation"]["training_eligible"] is False
    assert report["transfer"]["training_eligible"] is False
    for split, meta in report.items():
        raw=(root/(split+".jsonl")).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==meta["jsonl_sha256"]
        assert len(raw.splitlines())==meta["rows"]
        assert all(json.loads(line)["training_eligible"]==(split=="train") for line in raw.splitlines())
    assert json.loads((root/"manifest.json").read_text())["complete"]
    with pytest.raises(FileExistsError):
        export(root)
