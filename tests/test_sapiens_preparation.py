from super_professeur.sapiens_preparation import audit,normalize,shape,overlap,duplicate_groups
from super_professeur.genesis_certificates import checksum

def test_historical_inventory_is_not_training_authorization():
    r=audit()
    assert r["inventory_checks_passed"],r["checks"]
    assert r["datasets"]["arithmetic"]["counts"]=={"train":192,"validation":48,"transfer":48}
    d=r["datasets"]["editorial_knowledge"]
    assert d["documents"]==250 and d["domains"]==27
    assert d["paired_rows"]=={"train":338,"validation":54,"test":54,"additional_holdout":54}
    assert d["additional_holdout_previously_in_historical_training_data"]==27
    assert r["approved_training_rows"]==0
    assert not r["technical_pilot_ready"] and not r["independent_evaluation_available"]
    assert not r["license_and_provenance_audit_complete"] and not r["automatic_promotion"]
    assert r["sha256"]==checksum({k:v for k,v in r.items() if k!="sha256"})

def test_normalization_and_number_mask():
    assert normalize(" Ａ   B ")=="a b"
    assert shape("Find 12.5 and 4")==shape("Find 2.0 and 10")
    assert overlap([" Ａ  B"],["a b"])==1
    assert duplicate_groups(["X"," x ","Y"])==1

def test_reproducible_inventory():
    assert audit()==audit()
