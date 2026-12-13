from super_professeur.sapiens import statistics
from super_professeur.sapiens_verify import verified

def test_statistics_checker():
    inputs={"values":["-2","1/3","4","2.5"]}
    out=statistics(**inputs)
    assert verified("statistics",inputs,out)["status"]=="verified"
    for key in ("mean","median","min","max","population_variance"):
        assert verified("statistics",inputs,{**out,key:"999"})["status"]=="mismatch"
    assert verified("statistics",inputs,{**out,"count":5})["status"]=="mismatch"
