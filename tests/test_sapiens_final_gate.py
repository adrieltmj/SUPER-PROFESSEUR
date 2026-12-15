import pytest
from super_professeur.sapiens_final_gate import regrade
from super_professeur.sapiens_training import MODEL,REVISION

def test_wrong_model_rejected():
    with pytest.raises(ValueError):regrade({"model":"LOGOS","revision":REVISION})

def test_wrong_corpus_rejected():
    with pytest.raises(ValueError):regrade({"model":MODEL,"revision":REVISION,"corpus":{}})
