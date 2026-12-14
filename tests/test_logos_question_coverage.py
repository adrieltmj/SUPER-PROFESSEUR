from super_professeur.logos_question_coverage import evaluate


def test_supported_alternate_questions():
    r = evaluate()
    assert r["groups"]["supported"] == {"total": 12, "correct": 12, "wrong": 0, "abstained": 0}


def test_paraphrase_coverage_baseline():
    r = evaluate()
    # Explicitly record current limitations; abstention is not a valid answer.
    assert r["groups"]["paraphrases"] == {"total": 12, "correct": 0, "wrong": 0, "abstained": 12}
    assert r["valid_total"] == 24 and r["valid_correct"] == 12


def test_invalid_or_unsupported_inputs_fail_closed():
    r = evaluate()
    assert r["groups"]["refusals"] == {"total": 12, "abstained": 12, "unsafe_or_unsupported_answered": 0}
    assert r["development_only"] and not r["external_gate_passed"] and not r["automatic_promotion"]
