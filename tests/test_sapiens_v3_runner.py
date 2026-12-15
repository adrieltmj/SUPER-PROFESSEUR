import pytest
from super_professeur.sapiens_v3_runner import write,baseline_metadata
from super_professeur.sapiens_independent import read

def test_json_is_immutable(tmp_path):
    p=tmp_path/"stage.json"
    write(p,{"complete":True})
    assert read(p)=={"complete":True}
    with pytest.raises(FileExistsError):write(p,{"complete":False})
    assert read(p)=={"complete":True}

def test_invalid_baseline():
    with pytest.raises(ValueError):baseline_metadata({"examples":192,"optimizer_steps":48,"weights_changed":True})
    assert baseline_metadata({"examples":384,"optimizer_steps":96,"weights_changed":True})["examples"]==384
