from super_professeur.sapiens_v5_audit import audit,evidence
from super_professeur.sapiens_v5_selection import Selection
from super_professeur.sapiens_curriculum import digest
from super_professeur.sapiens_v4_balanced import normalize

def test_corpus_audit():
    report=audit()
    assert report["training_examples"]==736
    assert report["evaluation_counts"]=={"development":56,"final":84}
    assert report["exact_prompt_overlap"]==0
    assert report["all_correct_simulation"]["finished"]
    assert report["all_wrong_simulation"]["finished"]
    assert all(x["correct"]==92 for x in report["all_correct_simulation"]["blocks"])
    assert all(x["correct"]==0 for x in report["all_wrong_simulation"]["blocks"])
    assert not report["training_performed"] and not report["tokenizer_checked"]

def test_separate_evaluation_sets_and_selector():
    sets=evidence()
    dev,final=sets["development"],sets["final"]
    assert not ({normalize(r["prompt"]) for r in dev}&{normalize(r["prompt"]) for r in final})
    assert not ({r["group"] for r in dev}&{r["group"] for r in final})
    selector=Selection(dev,digest(dev),"a"*64,{r["prompt"] for r in final})
    report={"suite_sha256":digest(dev),"adapter_sha256":"a"*64,"records":[{"id":r["id"],"completed":True,"output":r.get("chosen",r["expected"])} for r in dev]}
    result=selector.observe(0,"a"*64,report)
    assert result["summary"]["correct"]==56
    assert result["summary"]["critical_failures"]==0
