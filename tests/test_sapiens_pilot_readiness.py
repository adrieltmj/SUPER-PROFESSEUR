from copy import deepcopy
import pytest
from super_professeur.genesis_certificates import checksum
from super_professeur.sapiens_pilot_readiness import check_declaration,expected_bindings,VERSION,SCOPE
from super_professeur.sapiens_sealed_evaluation import DOMAINS

def fixture():
    sheet={"suite":"test","declared_author":"author","declared_custodian":"custodian","key_sha256":"a"*64,
           "questions":[{"id":f"{d}-{l}-{i}","domain":d,"language":l,"prompt":f"fixture {d}-{l}-{i}"}
                        for d in DOMAINS for l in ("fr","en") for i in range(6)]}
    corpus={"sha256":"b"*64,"split_sha256":{"train":"c"*64}}
    bindings=expected_bindings(corpus,"d"*64,"e"*64,sheet)
    declaration={"protocol":VERSION,"scope":SCOPE,"bindings":bindings,"declared_operator":"local operator",
                 "rights_and_provenance_review":"fixture review","independent_suite_custody_review":"fixture custody",
                 "environment_review":"fixture environment","local_compute_authorization":"fixture local permission"}
    return bindings,declaration

def test_declaration_does_not_authenticate_authorization():
    b,d=fixture();r=check_declaration(d,b,expected_sha256=checksum(d))
    assert r["operator_declaration_matches"] and not r["authorization_authenticated"]
    assert not r["independent_review_verified"]

@pytest.mark.parametrize("change",["missing","wrong_scope","wrong_hash","other_corpus","blank","paid"])
def test_reject_missing_or_changed_bindings(change):
    b,d=fixture();h=checksum(d)
    if change=="missing":d.pop("rights_and_provenance_review")
    elif change=="wrong_scope":d["scope"]="full_training"
    elif change=="wrong_hash":h="0"*64
    elif change=="other_corpus":d["bindings"]={**b,"training_split_sha256":"f"*64}
    elif change=="blank":d["local_compute_authorization"]=""
    else:d["paid_compute"]=True
    if change!="wrong_hash":h=checksum(d)
    with pytest.raises(ValueError):check_declaration(d,b,expected_sha256=h)
