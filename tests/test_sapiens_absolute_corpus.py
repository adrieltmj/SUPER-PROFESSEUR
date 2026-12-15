import json
import pytest
from super_professeur.sapiens_absolute_corpus import generate,validate,inventory,grade,task,export,FAMILIES

def test_counts_and_split_isolation():
    report=inventory()
    assert report["total_counts"]=={"train":8512,"validation":1496,"transfer":1496}
    assert report["total_examples"]==11504
    m=report["new_corpus"]
    assert m["canonical_targets_checked"]==5120
    assert m["translation_groups"]==2560
    assert len(m["domains"])==8
    assert not set(m["families"]["train"])&set(m["families"]["transfer"])
    assert not report["integrated_into_training_runner"]

def test_all_families_and_grade_rejections():
    for fs in FAMILIES.values():
        for f in fs:
            for a,b,c in ((2,3,4),(80,80,80)):
                fr,answer=task(f,a,b,c,"fr")
                en,other=task(f,a,b,c,"en")
                assert fr!=en and answer==other
                row={"completion":answer}
                assert grade(row,answer)
                wrong=json.loads(answer);wrong["steps"][0]["unit"]="wrong"
                assert not grade(row,json.dumps(wrong))
                assert not grade(row,'{"steps":[],"steps":'+json.dumps(json.loads(answer)["steps"])+'}')
    with pytest.raises(ValueError):task("braking",0,2,3,"fr")

def test_export_separates_targets(tmp_path):
    dst=tmp_path/"corpus";m=export(dst)
    assert len(m["files_sha256"])==5
    for split in ("validation","transfer"):
        rows=[json.loads(x) for x in (dst/(split+".jsonl")).read_text().splitlines()]
        assert len(rows)==512 and all("completion" not in r and "values" not in r for r in rows)
        assert len((dst/(split+"_keys.jsonl")).read_text().splitlines())==512
    with pytest.raises(FileExistsError):export(dst)
