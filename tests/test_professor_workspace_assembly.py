import pytest
from fastapi.testclient import TestClient
from super_professeur.professor_workspace_assembly import assembly,frame
from super_professeur.logos_omega_teaching_api import create_app

def part(**kwargs):
    return {"shape":"box","dimensions":["2","2","2"],"position":["0","0","0"],
            "displacement":["0","4","0"],"rotation":"90",**kwargs}

def test_two_keyframe_pose_and_offsets():
    scene=assembly([part(),part(position=["10","0","0"],rotation="0")])
    a,b=frame(scene,0),frame(scene,1)
    assert len(a["vertices"])==16 and len(a["faces"])==12
    assert a["vertices"][0]==[-1,-1,-1]
    assert b["vertices"][0]==pytest.approx([-1,3,1])
    assert b["vertices"][8]==pytest.approx([9,3,-1])
    assert all(i>=8 for f in a["faces"][6:] for i in f)
    assert frame(scene,.5)["vertices"][0]==pytest.approx([-2**.5,1,0])
    assert not scene["collision_checked"] and not scene["manufacturing_approved"]

def test_camera_bound_covers_all_frames():
    scene=assembly([part(position=["-8","1","2"],displacement=["16","4","-2"])])
    import math
    for t in (0,.25,.5,.75,1):
        assert all(math.hypot(*v)<=scene["camera_radius"] for v in frame(scene,t)["vertices"])

@pytest.mark.parametrize("parts",[[],[part()]*9,[part(rotation="361")],[part(position=["9999","0","0"],displacement=["2","0","0"])],[part(displacement=["1","2"])],[part(extra="x")],[part(dimensions=["0","1","1"])]])
def test_invalid_assembly(parts):
    with pytest.raises(ValueError):assembly(parts)

@pytest.mark.parametrize("t",[-.1,1.1,float("nan"),True])
def test_invalid_timeline(t):
    with pytest.raises(ValueError):frame(assembly([part()]),t)

def test_strict_api():
    c=TestClient(create_app())
    assert c.post("/workspace/3d/assembly",json={"parts":[part()]}).json()["interpolation"]=="linear"
    assert c.post("/workspace/3d/assembly",json={"parts":[part(rotation=90)]}).status_code==422
    assert c.post("/workspace/3d/assembly",json={"parts":[part()]*9}).status_code==422
