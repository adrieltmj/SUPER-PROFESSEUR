from super_professeur.sapiens_v4_cache import canonical
from super_professeur.sapiens_v4_rehearsal import corpus,plan,validate
from super_professeur.sapiens_curriculum import digest

def test_private_snapshot():
    calls=[]
    @canonical
    def build():
        calls.append(1)
        return {"nested":[{"value":1}]}
    a=build()
    a["nested"][0]["value"]=99
    assert build()=={"nested":[{"value":1}]}
    assert len(calls)==1

def test_rehearsal_cache_mutation_isolation():
    sources=corpus()
    expected=digest(sources)
    sources["v1"][0]["chosen"]="corrupted"
    assert digest(corpus())==expected
    batches=plan()
    expected=digest(batches)
    batches[0][0]["id"]="corrupted"
    assert digest(plan())==expected
    assert validate(plan())["schedule_sha256"]==expected
