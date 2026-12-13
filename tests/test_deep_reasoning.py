import pytest
from super_professeur.sapiens_proofs import proof,consistency
from super_professeur.sapiens_external import evaluate
from super_professeur.sapiens import ReasoningError

def test_chain():
    premises=["P",["implies","P","Q"],["implies","Q","R"]]
    steps=[{"rule":"modus_ponens","refs":[0,1],"expression":"Q"},{"rule":"modus_ponens","refs":[3,2],"expression":"R"}]
    assert proof(premises,"R",steps)["status"]=="proved"

def test_invalid_converse():
    r=proof([["implies","P","Q"],"Q"],"P",[{"rule":"modus_ponens","refs":[0,1],"expression":"P"}])
    assert r["status"]=="invalid_proof" and r["counterexample"]=={"P":False,"Q":True}

def test_contradiction():
    p=["R","P",["not","P"],"Q"]
    r=consistency(p)
    assert r["status"]=="inconsistent" and r["contradiction_indices"]==[1,2]
    assert proof(p,"Q",[])["status"]=="inconsistent_premises"

def test_consistent():
    assert consistency(["P",["implies","P","Q"]])["status"]=="consistent"
    assert consistency([])["status"]=="consistent"

def test_modus_tollens():
    assert proof([["implies","P","Q"],["not","Q"]],["not","P"],[{"rule":"modus_tollens","refs":[0,1],"expression":["not","P"]}])["verified"]

def test_hypothetical_syllogism():
    assert proof([["implies","P","Q"],["implies","Q","R"]],["implies","P","R"],[{"rule":"hypothetical_syllogism","refs":[0,1],"expression":["implies","P","R"]}])["verified"]

def test_conjunction():
    r=proof(["P","Q"],"Q",[{"rule":"and_intro","refs":[0,1],"expression":["and","P","Q"]},{"rule":"and_elim","refs":[2],"expression":"Q"}])
    assert r["verified"]

def test_incomplete():
    assert proof(["P","Q"],"Q",[{"rule":"reiterate","refs":[0],"expression":"P"}])["status"]=="valid_but_incomplete"

@pytest.mark.parametrize("refs",[[1],[-1],[True],[]])
def test_invalid_references(refs):
    with pytest.raises(ReasoningError):proof(["P"],"P",[{"rule":"reiterate","refs":refs,"expression":"P"}])

def test_external_suite():
    suite={"suite":"example","source":"local test fixture","cases":[{"id":"1","kind":"question","input":"calcule 2+2","expected":{"status":"solved","answer":"4"}},{"id":"2","kind":"logic","input":{"premises":["P"],"conclusion":"P"},"expected":True}]}
    r=evaluate(suite,None)
    assert r["passed"]==2 and len(r["suite_sha256"])==64 and not r["independent_provenance_verified"]
    suite["cases"][0]["expected"]["answer"]="5"
    assert evaluate(suite,None)["passed"]==1

def test_duplicate_cases():
    item={"id":"1","kind":"question","input":"2+2","expected":{"status":"solved","answer":"4"}}
    with pytest.raises(ValueError):evaluate({"suite":"x","source":"y","cases":[item,item]},None)
