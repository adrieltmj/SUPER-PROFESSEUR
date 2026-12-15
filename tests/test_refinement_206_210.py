import pytest
from fastapi.testclient import TestClient
from super_professeur.main import create_app
from super_professeur.config import Settings
from super_professeur.logos_deduction import deduce
from super_professeur.sapiens_refinement import coverage,replay_round,experiment_budget
from super_professeur.sapiens_staged_training import experiment_config,run
from super_professeur.sapiens_supremacy import combined

def test_deduction():
    r=deduce("ideal_dc_resistor",{"current_a":"2","resistance_ohm":"3","duration_s":"5"},"energy_j")
    assert r["answer"]=="60" and len(r["trace"])==3 and r["checked_relations"]==3
    r=deduce("ideal_dc_resistor",{"voltage_v":"6","resistance_ohm":"3","energy_j":"60"},"duration_s")
    assert r["answer"]=="5"
    assert deduce("uniform_motion",{"distance_m":"10","speed_m_s":"2","duration_s":"6"},"duration_s")["status"]=="inconsistent"
    assert deduce("uniform_motion",{"distance_m":"10"},"speed_m_s")["status"]=="underdetermined"

def test_memory(tmp_path):
    with TestClient(create_app(Settings(database=str(tmp_path/"db.sqlite")))) as c:
        root="/v3/sapiens/refinement"
        assert c.get(root+"/memory").status_code==401
        def user(name):
            u={"username":name,"password":"long-test-password"}
            assert c.post("/auth/register",json=u).status_code==201
            return {"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
        a,b=user("student"),user("other")
        body={"model":"uniform_motion","facts":{"distance_m":"12","speed_m_s":"3"},"goal":"duration_s"}
        assert c.post(root+"/memory",json=body,headers=a).status_code==422
        r=c.post(root+"/memory",json=body|{"confirmed":True},headers=a)
        assert r.status_code==201
        ident=r.json()["id"];uri=root+"/memory/"+ident
        assert c.get(uri,headers=b).status_code==404
        assert c.get(uri,headers=a).json()["deduction"]["answer"]=="4"
        assert c.get(root+"/memory",headers=b).json()["memories"]==[]
        assert c.delete(uri,headers=a).status_code==200
        assert c.get(uri,headers=a).status_code==404

def test_training_plan(tmp_path):
    assert experiment_config("baseline","cpu")["stage_repeats"]==1
    cfg=experiment_config("adamw_repeat","cuda")
    assert cfg["stage_repeats"]==3 and cfg["optimizer"]=="adamw_stage_reset"
    r=experiment_budget("adamw_repeat","1","10","2","3")
    assert r["optimizer_updates"]==81 and r["generation_cases"]==50 and r["within_declared_cap"]
    with pytest.raises(ValueError):run(tmp_path/"blocked",preset="adamw_repeat")
    assert not (tmp_path/"blocked").exists()
    r=coverage()
    assert r["splits"]["train"]["examples"]==4416
    assert r["splits"]["transfer"]["examples"]==984
    rows,_=combined()
    row=rows["train"][0]
    result=replay_round([{"id":row["id"],"output":"incorrect"}])
    assert result["replay"]["repair_examples"]==1
    with pytest.raises(ValueError):replay_round([{"id":rows["validation"][0]["id"],"output":"incorrect"}])
