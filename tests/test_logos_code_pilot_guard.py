import sys
from pathlib import Path
from collections import Counter
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from logos_code_pilot_guard import select,SOURCES,SCIENCE

def rows():
    counts=(300,16,12,480,480,480,480,480)
    return [{"id":f"{s}-{i}","source":s,"split":"train","family":str(i%4)} for s,n in zip(SOURCES+SCIENCE,counts) for i in range(n)]

def test_full_pilot():
    r=rows()
    selected=select(r,240)
    assert selected==select(list(reversed(r)),240)
    assert len({x["id"] for x in selected})==240
    c=Counter(x["source"] for x in selected)
    assert [c[s] for s in SOURCES]==[152,16,12]
    assert [c[s] for s in SCIENCE]==[12]*5
    assert all(x["source"] in SCIENCE for x in selected[3::4])

@pytest.mark.parametrize("steps",[0,241,244,400,239,True])
def test_limit(steps):
    with pytest.raises(ValueError): select(rows(),steps)

def test_no_leak_or_duplicate():
    r=rows()
    with pytest.raises(ValueError): select(r+[r[0]],240)
    r[0]["split"]="holdout"
    with pytest.raises(ValueError): select(r,240)
