import hashlib
import json
from fractions import Fraction
import pytest
from super_professeur.logos_omega_examiner import validate_questions,grade,read_committed
from super_professeur.logos_omega_foundation import DOMAINS,LANGS,digest
from super_professeur.logos_omega_data import dataset

@pytest.fixture(scope="module")
def fixture_exam():
    # Synthetic mechanics fixture only. Not an independent examination.
    rows=[];key={}
    for domain in DOMAINS:
        for j,language in enumerate(LANGS):
            for i in range(100):
                a=4000+j*100+i
                if domain=="linear_equation":p=[a,2,3*a+2];v="3"
                elif domain=="mean":p=[a,a+2];v=str(a+1)
                elif domain=="fraction_addition":p=[str(Fraction(a,3)),"1/7"];v=str(Fraction(a,3)+Fraction(1,7))
                elif domain=="kinetic_energy":p=[a,2];v=str(2*a)+" J"
                elif domain=="rectangle_area":p=[a,2];v=str(2*a)+" m²"
                else:p=[a,2];v=str(2*a)+" V"
                r={"domain":domain,"language":language,"prompt":f"synthetic fixture {domain} {language} {a}","parameters":p}
                r["id"]=digest(r)
                rows.append(r);key[r["id"]]=v
    return rows,key

def test_numeric_gate_is_not_external_certification(fixture_exam):
    rows,key=fixture_exam
    r=grade(rows,key,key,mode="symbolic_reference")
    assert r["manifest"]["cases"]==1200
    assert r["correct"]==1200 and r["numeric_threshold_passed"]
    assert not r["external_gate_passed"] and not r["mode_independently_verified"]
    assert not r["automatic_promotion"]
    p=key.copy()
    for row in rows[:11]:p[row["id"]]=""
    bad=grade(rows,key,p,mode="neural_only")
    assert not bad["numeric_threshold_passed"]
    assert bad["accuracy"]>0.98

def test_reject_reused_or_duplicate_problems(fixture_exam):
    rows,key=fixture_exam
    with pytest.raises(ValueError,match="duplicate"):
        validate_questions(rows[:-1]+[rows[0]])
    original=next(iter(dataset()))
    r={"domain":original["topic"],"language":original["language"],"prompt":"reused training problem","parameters":original["parameters"]}
    r["id"]=digest(r)
    with pytest.raises(ValueError,match="previously used"):
        validate_questions([r]+rows[1:])

def test_committed_bytes(tmp_path):
    p=tmp_path/"exam.json"
    p.write_text(json.dumps(["example"]))
    sha=hashlib.sha256(p.read_bytes()).hexdigest()
    assert read_committed(p,sha)==["example"]
    p.write_text("[]")
    with pytest.raises(ValueError,match="commitment"):
        read_committed(p,sha)

def test_paired_retention_catches_hidden_regression(fixture_exam):
    from super_professeur.logos_omega_examiner import grade_paired
    rows,key=fixture_exam
    base=key.copy();candidate=key.copy()
    for row in rows[100:105]:base[row["id"]]=""
    for row in rows[:3]:candidate[row["id"]]=""
    report=grade_paired(rows,key,base,candidate,mode="neural_only")
    assert report["after"]["numeric_threshold_passed"]
    assert report["gained"]==5 and report["lost"]==3
    assert report["checks"]["retention_at_least_95"]
    assert not report["checks"]["no_cell_regression"]
    assert not report["numeric_paired_gate_passed"]
    good=grade_paired(rows,key,base,key,mode="neural_only")
    assert good["numeric_paired_gate_passed"] and good["retention"]==1.0
    assert not good["external_gate_passed"]
