import pytest
from super_professeur.sapiens_cpu_multitask_smoke import select,run

def test_select():
    rows=[{"source":s,"id":str(i)} for i,s in enumerate(("indexed","indexed","universal","advanced","deep"))]
    assert select(rows,list(range(5)))==[("0",0),("2",2),("3",3),("4",4)]
    with pytest.raises(ValueError):select(rows[:-1],list(range(4)))
    with pytest.raises(ValueError):select(rows,[])
def test_opt_in(tmp_path):
    with pytest.raises(ValueError):run(tmp_path/"cpu")
    assert not (tmp_path/"cpu").exists()
