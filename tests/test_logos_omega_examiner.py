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


def test_private_exam_projection_and_commitments(fixture_exam,tmp_path):
    from super_professeur.logos_omega_examiner import export_inference_questions,validate_inference_questions
    rows,key=fixture_exam
    private=tmp_path/"private.json"
    private.write_text(json.dumps(rows))
    out=tmp_path/"inference.json"
    report=export_inference_questions(private,hashlib.sha256(private.read_bytes()).hexdigest(),out)
    public=read_committed(out,report["inference_questions_sha256"])
    assert report["cases"]==1200
    assert public==[{"id":r["id"],"prompt":r["prompt"]} for r in rows]
    assert validate_inference_questions(public)["cases"]==1200
    with pytest.raises(FileExistsError):
        export_inference_questions(private,report["private_questions_sha256"],out)
    with pytest.raises(ValueError,match="question-only"):
        validate_inference_questions(rows)
    with pytest.raises(ValueError,match="Duplicate"):
        validate_inference_questions(public[:-1]+[public[0]])


def test_seal_validates_key_before_export(fixture_exam,tmp_path):
    from super_professeur.logos_omega_examiner import seal_exam
    rows,key=fixture_exam
    q=tmp_path/"private.json";k=tmp_path/"key.json"
    q.write_text(json.dumps(rows));k.write_text(json.dumps(key))
    qs=hashlib.sha256(q.read_bytes()).hexdigest()
    ks=hashlib.sha256(k.read_bytes()).hexdigest()
    root=tmp_path/"sealed"
    seal=seal_exam(q,k,private_sha256=qs,key_sha256=ks,output_dir=root)
    assert seal["cases"]==1200 and seal["answer_key_sha256"]==ks
    assert not seal["external_gate_passed"] and not seal["independence_verified"]
    assert json.loads((root/"seal.json").read_text())==seal
    assert read_committed(root/"inference.json",seal["inference_questions_sha256"])==[
        {"id":r["id"],"prompt":r["prompt"]} for r in rows]
    with pytest.raises(FileExistsError):
        seal_exam(q,k,private_sha256=qs,key_sha256=ks,output_dir=root)
    bad=key.copy();bad[rows[0]["id"]]=""
    k.write_text(json.dumps(bad))
    with pytest.raises(ValueError,match="commitment"):
        seal_exam(q,k,private_sha256=qs,key_sha256=ks,output_dir=tmp_path/"tampered")
    with pytest.raises(ValueError,match="Invalid answer"):
        seal_exam(q,k,private_sha256=qs,key_sha256=hashlib.sha256(k.read_bytes()).hexdigest(),
                  output_dir=tmp_path/"invalid")
    assert not (tmp_path/"tampered").exists() and not (tmp_path/"invalid").exists()


def test_sealed_grading_binds_model_and_files(fixture_exam,tmp_path):
    from super_professeur.logos_omega_examiner import seal_exam,grade_sealed
    from super_professeur.logos_v3_provider import MANIFEST_SHA,ADAPTER_SHA
    from super_professeur.logos_omega_gpu_exam import BASE_SHA
    rows,key=fixture_exam
    def write(name,value):
        p=tmp_path/name
        p.write_text(json.dumps(value))
        return p,hashlib.sha256(p.read_bytes()).hexdigest()
    q,qs=write("questions.json",rows)
    k,ks=write("key.json",key)
    b,bs=write("base.json",key)
    c,cs=write("candidate.json",key)
    root=tmp_path/"sealed"
    seal=seal_exam(q,k,private_sha256=qs,key_sha256=ks,output_dir=root)
    sp=root/"seal.json";ss=hashlib.sha256(sp.read_bytes()).hexdigest()
    report={"question_file_sha256":seal["inference_questions_sha256"],
            "inference_questions_digest":digest([{"id":r["id"],"prompt":r["prompt"]} for r in rows]),
            "cases":len(rows),"base_parameter_sha256":BASE_SHA,
            "adapter_manifest_sha256":MANIFEST_SHA,"adapter_parameter_sha256":ADAPTER_SHA,
            "mode":"neural_only","training_performed":False,"answer_key_loaded":False,
            "external_validation":False,"automatic_promotion":False,
            "base_predictions_sha256":bs,"candidate_predictions_sha256":cs}
    rp,rs=write("report.json",report)
    result=grade_sealed(q,k,b,c,sp,rp,seal_sha256=ss,report_sha256=rs)
    assert result["numeric_paired_gate_passed"]
    assert not result["external_gate_passed"]
    assert result["sealed_evidence"]["commitments_consistent"]
    assert not result["sealed_evidence"]["operator_authenticity_verified"]
    for change in ({"question_file_sha256":"0"*64},{"adapter_parameter_sha256":"0"*64},
                   {"answer_key_loaded":True},{"mode":"tool_assisted"}):
        rp,rs=write("report.json",{**report,**change})
        with pytest.raises(ValueError,match="GPU"):
            grade_sealed(q,k,b,c,sp,rp,seal_sha256=ss,report_sha256=rs)
    rp,rs=write("report.json",report)
    c.write_text("{}")
    with pytest.raises(ValueError,match="commitment"):
        grade_sealed(q,k,b,c,sp,rp,seal_sha256=ss,report_sha256=rs)
    with pytest.raises(ValueError,match="commitment"):
        grade_sealed(q,k,b,b,sp,rp,seal_sha256="0"*64,report_sha256=rs)
