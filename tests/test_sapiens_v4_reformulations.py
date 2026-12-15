from fractions import Fraction
import pytest
from super_professeur.sapiens_v4_reformulations import generate,validate,oracle

@pytest.mark.parametrize("family,expected",[("printing",197),("heating",99),("cable",Fraction(98,3)),("machine_energy",206)])
def test_known_targets(family,expected):
    assert oracle(family,(100,2,3,7))==expected

def test_balanced_invariance():
    rows=generate();report=validate(rows)
    assert report["examples"]==96 and report["groups"]==32
    assert report["variants"]=={"base":32,"paraphrase":32,"counterfactual":32}
    assert report["languages"]=={"en":48,"fr":48}
    assert generate()==rows and report["training_performed"] is False

def test_reject_tampering_and_invalid_values():
    with pytest.raises(ValueError):oracle("cable",(1,2,3,4))
    rows=generate();rows[0]={**rows[0],"expected":"999999"}
    with pytest.raises(ValueError):validate(rows)
