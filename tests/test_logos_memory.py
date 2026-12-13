import sqlite3
import pytest
from super_professeur.logos_memory import Memory
from super_professeur.logos_teacher import pack_curriculum
from super_professeur.logos_link import encode

def test_quarantine_and_persistence(tmp_path):
    path=tmp_path/"memory.sqlite"
    mem=Memory(path)
    packet=pack_curriculum()["train"]
    assert mem.ingest(packet)=={"added":192,"duplicates":0}
    assert mem.ingest(packet)=={"added":0,"duplicates":192}
    assert mem.search("moyenne")==[]
    assert mem.admit_training_templates(packet)=={"admitted":192,"new":0}
    reopened=Memory(path)
    assert reopened.stats()=={"quarantined":0,"template_verified":192}
    rows=reopened.search("moyenne",domain="mean",language="fr",limit=3)
    assert len(rows)==3
    assert all(r["training_eligible"] and r["topic"]=="mean" and r["language"]=="fr" for r in rows)

def test_no_evaluation_or_untrusted_admission(tmp_path):
    mem=Memory(tmp_path/"memory.sqlite")
    for split in ("validation","transfer"):
        p=pack_curriculum()[split]
        mem.ingest(p)
        with pytest.raises(ValueError):
            mem.admit_training_templates(p)
    unknown=encode([{"k":"K","d":"mean","l":"fr","s":"unverified","t":"moyenne fake"}])
    mem.ingest(unknown)
    with pytest.raises(ValueError):
        mem.admit_training_templates(unknown)
    assert mem.search("moyenne")==[]
    assert mem.stats()["quarantined"]==97

def test_corrupted_lesson_and_bounds(tmp_path):
    path=tmp_path/"memory.sqlite"
    mem=Memory(path)
    mem.admit_training_templates(pack_curriculum()["train"])
    with sqlite3.connect(path) as db:
        db.execute("UPDATE knowledge SET lesson='{}'")
    with pytest.raises(ValueError):
        mem.search("mean")
    for query,limit in (("",1),("a"*257,1),("mean",21),("mean",True)):
        with pytest.raises(ValueError):
            mem.search(query,limit=limit)
