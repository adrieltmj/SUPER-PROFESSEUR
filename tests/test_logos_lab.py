import hashlib
import json
import struct
from pathlib import Path
import zipfile
import pytest

from super_professeur import logos_candidate as candidate
from super_professeur.logos_paired import paired, run_verified
from super_professeur.logos_diagnostic import suite
from super_professeur.logos_corpus_audit import audit_rows, audit_bundle, split_candidates, PARTITIONS
from super_professeur.logos_assessment import exam, transfer
from super_professeur.logos_progress import progress
from super_professeur.logos_inquiry import freeze, evaluate, replay

ROOT = Path(__file__).resolve().parents[1]


def test_restoration(tmp_path, monkeypatch):
    source = tmp_path / "original.zip"
    with zipfile.ZipFile(source, "w") as z:
        z.writestr("step/adapter_config.json", "{}")
        z.writestr("step/opaque.bin", b"not deserialized")
    raw = source.read_bytes()
    with pytest.raises(ValueError):
        candidate.restore_v3(source, tmp_path)
    inspect = candidate.archive.inspect_archive
    monkeypatch.setattr(candidate.archive, "inspect_archive", lambda path:
                       inspect(path, hashlib.sha256(raw).hexdigest(), len(raw), 2))
    result = candidate.restore_v3(source, tmp_path)
    restored = Path(result["restored_at"])
    assert result["restored_files_verified"]
    assert (restored / "step/opaque.bin").read_bytes() == b"not deserialized"
    assert source.read_bytes() == raw
    monkeypatch.setattr(candidate, "hash_file", lambda _: "wrong")
    with pytest.raises(ValueError, match="restored"):
        candidate.restore_v3(source, tmp_path)
    assert list(tmp_path.glob("logos-v3-*")) == [restored]


def fake_base(tmp):
    cfg = dict(model_type="qwen2", vocab_size=2, hidden_size=1, num_attention_heads=1,
               intermediate_size=4, max_position_embeddings=128, num_hidden_layers=1)
    (tmp / "config.json").write_text(json.dumps(cfg))
    for name in ("tokenizer.json", "tokenizer_config.json"):
        (tmp / name).write_text("{}")
    header = {}
    for i, key in enumerate(["model.embed_tokens.weight", "lm_head.weight",
                             "model.layers.0.self_attn.q_proj.weight"]):
        header[key] = dict(shape=[2,1], dtype="F32", data_offsets=[8*i, 8*i+8])
    raw = json.dumps(header).encode()
    (tmp / "model.safetensors").write_bytes(struct.pack("<Q",len(raw))+raw+bytes(24))
    return dict(files=candidate.inventory(tmp)["files"], parameters=6, origin="test",
                revision="v1", rights_reference="fixture")


def test_reference(tmp_path):
    ref = fake_base(tmp_path)
    with pytest.raises(ValueError, match="14B"):
        candidate.verify(tmp_path, ref)
    result = candidate.verify(tmp_path, ref, target_14b=False)
    assert result["checkpoint_integrity_verified"] and not result["model_loaded"]
    (tmp_path / "tokenizer.json").write_text('{"changed": true}')
    with pytest.raises(ValueError, match="hashes"):
        candidate.verify(tmp_path, ref, target_14b=False)
    with pytest.raises(PermissionError):
        run_verified(tmp_path, ref, seed=1)


@pytest.mark.parametrize("name", ["adapter_config.json","pytorch_model.bin","weights.py","other.safetensors"])
def test_block_conflicting_files(tmp_path, name):
    fake_base(tmp_path)
    (tmp_path/name).write_bytes(b"extra")
    with pytest.raises(ValueError):
        candidate.inventory(tmp_path)


def test_symlink(tmp_path):
    fake_base(tmp_path)
    (tmp_path/"other").symlink_to(tmp_path/"config.json")
    with pytest.raises(ValueError):
        candidate.inventory(tmp_path)


def test_resources():
    r = candidate.resources(14_000_000_000, tokens=36000, tokens_per_second=10, hourly_price=.4)
    assert r["estimated_compute_cost"] == .4 and r["weight_only_bytes"]["16"] == 28_000_000_000
    with pytest.raises(ValueError):
        candidate.resources(7, tokens=5)


def test_paired():
    answers = [str(row[4]) for row in suite(91, 1)]
    responses = iter(["wrong"]*5 + [json.dumps({"finish": a}) for a in answers])
    report = paired(lambda _: next(responses), seed=91, count=1, seconds=30)
    assert report["delta"]["gains"] == 5 and not report["qualification_pass"]
    blocked = paired(lambda _: '{"tool":"prometheus.search","arguments":{"query":"x"}}',
                     seed=91, count=1, seconds=30)
    assert not blocked["tool_calls"] and all("rejection" in r for r in blocked["tool_trace"])
    bad = paired(lambda _: 0/0, seed=91, count=1, seconds=30)
    assert bad["delta"] is None and not bad["paired_complete"]


def test_assisted_receipt():
    reps = iter(["wrong"]*5 + ['{"tool":"veritas.conservation","arguments":'
        '{"initial":1,"final":1,"inputs":0,"outputs":0}}', "YES"] +
        ['{"finish":"x"}']*4)
    report = paired(lambda _: next(reps), seed=91, count=1, seconds=30)
    assert report["tool_calls"] == 1 and report["paired_complete"]


def test_audit(tmp_path):
    rows = [[part, str(i)*64, question, "a", ["f"*64]*3+[7,2]]
            for i,(part,question) in enumerate(zip(PARTITIONS, ["y 1", "y 2", "z 2"]))]
    a = audit_rows(rows)
    assert a["numeric_template_overlap"]["train_candidate/development"]["templates"] == 1
    bundle = tmp_path/"bundle.zip"
    raw = "\n".join(json.dumps(r) for r in rows).encode()
    with zipfile.ZipFile(bundle, "w") as z:
        z.writestr("corpus.jsonl", raw)
        z.writestr("bridge/suite.json", '[{"prompt":"Y 1"}]')
    ref = {"corpus_sha256": hashlib.sha256(raw).hexdigest(), "partitions": a["partitions"]}
    assert audit_bundle(bundle, ref)["exact_exam_overlap"] == 1
    ref["corpus_sha256"] = "0"*64
    with pytest.raises(ValueError):
        audit_bundle(bundle, ref)
    with pytest.raises(ValueError):
        audit_rows(rows + rows)


def test_connected_split():
    rows = [dict(id=str(i), source="s"+str(i), family="f"+str(i), prompt=chr(0x4e00+i)+" sample",
            answer="ok", reviewer="R", rights="original") for i in range(75)]
    rows[0]["source"] = rows[1]["source"]
    rows[1]["family"] = rows[2]["family"]
    report = split_candidates(rows)
    assert report == split_candidates(rows[::-1])
    assert len({report["splits"][str(i)] for i in range(3)}) == 1
    with pytest.raises(ValueError):
        split_candidates(rows[:3])


def test_exam():
    plan = {str(i): str(i%5) for i in range(100)}
    rows = [dict(id=k, accepted=True, critical=False, cost=.01, completed=True, confidence=.95)
            for k in plan]
    assert exam(5,plan,rows)["score_threshold_met"]
    assert not exam(5,plan,rows[5:])["score_threshold_met"]
    assert not exam(4,plan,rows)["score_threshold_met"]
    assert exam(4,{k:"math" for k in plan},rows)["score_threshold_met"]
    rows[0]["critical"] = True
    assert not exam(5,plan,rows)["score_threshold_met"]
    with pytest.raises(ValueError):
        exam(5,plan,rows+rows)


def test_n6():
    plan = {str(i): ["replication","open","impasse"][i//10] for i in range(30)}
    rows = [dict(id=k, accepted=True, critical=False, completed=True, cost=0, domain=str(int(k)%3),
                 human_correction=False, positive_claim=group!="impasse",
                 independently_reproduced=True, expert_reviewed=True) for k,group in plan.items()]
    result = exam(6,plan,rows)
    assert result["score_threshold_met"] and not result["qualification_pass"]
    rows[0]["expert_reviewed"] = False
    assert not exam(6,plan,rows)["score_threshold_met"]
    rows[0]["expert_reviewed"] = True
    rows[-1]["human_correction"] = True
    assert not exam(6,plan,rows)["score_threshold_met"]


def test_learning():
    row = dict(learner="A", before=.5, after=1, delayed=.75, assisted=False)
    assert transfer([row])["delayed_gain"] == .25
    with pytest.raises(ValueError):
        transfer([row,row])


def test_progress(tmp_path):
    path = ROOT/"docs/ROADMAP.md"
    r = progress(path)
    assert len(r["items"]) == 100
    item = r["items"][5]
    proof = tmp_path/"L006.proof"
    proof.write_bytes(b"example")
    record = {key:"fixture" for key in "author revision command environment threshold measurement date weights data".split()}
    record.update(task_sha256=item["task_sha256"], reviewer="different",
                  sha256=candidate.hash_file(proof), accepted=True)
    (tmp_path/"L006.json").write_text(json.dumps(record))
    assert progress(path, tmp_path)["items"][5]["review_declared"]
    proof.write_bytes(b"changed")
    with pytest.raises(ValueError):
        progress(path, tmp_path)


@pytest.mark.parametrize("refute", [False,True])
def test_study(refute):
    pytest.importorskip("numpy")
    data = [[i, 1+i*i] for i in range(28)]
    frozen = freeze("Quadratic?",data[:12],data[12:20],list(range(20,28)),1e-6)
    if refute:
        data[-1][1] += 2
    dossier = evaluate(frozen,data[20:],frozen["commitment"])
    assert (dossier["status"] == "refuted") is refute
    assert len(dossier["counterexamples"]) == int(refute)
    assert replay(dossier, dossier["dossier_sha256"])["replay_matches"]
    frozen["protocol"]["tolerance"] = 3
    with pytest.raises(ValueError):
        evaluate(frozen,data[20:],frozen["commitment"])


def test_regression_gate():
    from super_professeur.logos_assessment import review
    rows = [dict(id=str(i), accepted=True, critical=False, cost=0, completed=True) for i in range(100)]
    plan = {r["id"]: "math" for r in rows}
    past = exam(4, plan, rows)
    n5 = exam(5, {str(i): str(i%5) for i in range(100)}, rows)
    options = dict(citations_checked=100, citations_faithful=95, previous_level4=past,
                   level5=n5, teaching={"learners": 20, "delayed_gain": .1})
    assert review(past, **options)["numeric_screen"]["N5"]
    for r in rows[:3]:
        r["accepted"] = False
    assert not review(exam(4, plan, rows), **options)["numeric_screen"]["N5"]


def simple_step(name):
    return {"id":name, "tool":"newton.identity", "arguments":{"left":[1], "right":[1]},
            "depends_on":[]}


def test_persistence(tmp_path):
    from super_professeur import logos_session as s
    db = tmp_path/"session.sqlite"
    s.start(db,"identity?",calls=2,seconds=100)
    with pytest.raises(PermissionError):
        s.advance(db,[simple_step("a")])
    assert s.advance(db,[simple_step("a")],allow_execution=True)["remaining"] == 1
    with pytest.raises(ValueError):
        s.advance(db,[simple_step("a")],allow_execution=True)
    s.control(db,"pause")
    with pytest.raises(PermissionError):
        s.advance(db,[simple_step("b")],allow_execution=True)
    s.control(db,"resume")
    assert s.advance(db,[simple_step("b")],allow_execution=True)["state"] == "exhausted"
    with pytest.raises(PermissionError):
        s.advance(db,[simple_step("c")],allow_execution=True)


def test_interrupted(tmp_path,monkeypatch):
    from super_professeur import logos_session as s
    db = tmp_path/"session.sqlite"
    s.start(db,"identity?",calls=5,seconds=100)
    def crash(*args,**kwargs):
        raise RuntimeError("interrupted")
    monkeypatch.setattr(s,"execute_plan",crash)
    with pytest.raises(RuntimeError):
        s.advance(db,[simple_step("a")],allow_execution=True)
    assert s.status(db)["remaining"] == 4
    s.control(db,"pause")
    with pytest.raises(ValueError):
        s.control(db,"resume")
    assert s.control(db,"stop")["state"] == "stopped"


def test_stop_between_calls(tmp_path,monkeypatch):
    from super_professeur import logos_session as s, scientific_orchestration as plan
    db = tmp_path/"session.sqlite"
    s.start(db,"identity?",calls=5,seconds=100)
    execute = plan.execute
    def stop(*args):
        s.control(db,"stop")
        return execute(*args)
    monkeypatch.setattr(plan,"execute",stop)
    report=s.advance(db,[simple_step("a"),simple_step("b")],allow_execution=True)
    assert report["state"]=="stopped"
    assert report["history"][0]["result"]["journal"][1]["status"]=="suspended"


def test_actual_examples(tmp_path):
    pytest.importorskip("numpy")
    from super_professeur.logos_view import render
    examples = ROOT/"examples/logos"
    config = candidate.read_json(examples/"protocol.json")
    config["question"] = "</script><script>alert(1)</script>"
    frozen = freeze(**config)
    for key, label in [("observations","consistent_on_supplied_points"),("contradiction","refuted")]:
        actual = candidate.read_json(examples/(key+".json"))["observations"]
        dossier = evaluate(frozen,actual,frozen["commitment"])
        assert dossier["status"] == label
        body = render(ROOT/"docs/ROADMAP.md", dossier, dossier["dossier_sha256"])
        assert "<script>alert" not in body and "L100" in body
        with pytest.raises(ValueError):
            render(ROOT/"docs/ROADMAP.md", dossier, "wrong")


def test_qwen3_reference_completeness():
    from super_professeur import logos_qwen3 as q
    scan = {"architecture":"qwen3", "files":dict(q.SHA256),
            "stored_elements":q.PARAMETERS, "shape_sha256":q.SHAPES}
    assert len(set(q.SHA256.values())) == 8
    assert not q.check_reference(scan)["tokenizer_verified"]
    scan["files"].pop(next(iter(q.SHA256)))
    with pytest.raises(ValueError):
        q.check_reference(scan)
