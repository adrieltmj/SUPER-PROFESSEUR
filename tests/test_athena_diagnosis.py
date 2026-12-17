import json
import unittest
from tools.athena_diagnosis import diagnose, symptom


def grade(raw, expected):
    return dict(strict=raw == expected, semantic=raw.strip().upper() == expected)


class DiagnosisTests(unittest.TestCase):
    def test_signals(self):
        cases = [
            ("  ", "42", "empty"), ("−5/2", "5/2", "opposite_sign"),
            ("Réponse : -12.", "12", "opposite_sign"), ("1/0", "3", "invalid_fraction"),
            ("5", "UNKNOWN", "number_without_evidence"), ("indéterminé", "3", "abstention"),
            ("oui", "NO", "wrong_label"), ("8", "YES", "wrong_type"),
            ("0", "3", "numeric_mismatch"), ("6,5", "13/2", "unparsed"),
            ("Here is 7", "7", "unparsed"), ("1" * 20000, "0", "unparsed"),
            ("yes", "YES", "equivalent"), ("YES", "YES", "exact"),
        ]
        for raw, expected, tag in cases:
            with self.subTest(tag=tag):
                self.assertEqual(symptom(raw, expected, grade(raw, expected)), tag)

    def test_privacy_priority_and_order(self):
        rows = [dict(id="hidden" + str(i), domain="logic", language="fr", expected="YES",
                     prompt="private prompt") for i in range(5)]
        def make(values):
            return [dict(id=row["id"], raw=v) for row, v in zip(rows, values)]
        outputs = dict(base=make(["YES", "NO", "NO", "YES", "NO"])[::-1],
                       adapted=make(["secret output", "NO", "NO", "yes", "YES"]))
        report = diagnose(rows, outputs, grade)
        self.assertEqual(report["semantic_errors"], 3)
        self.assertEqual(report["format_only"], 1)
        self.assertEqual([(x["status"], x["count"]) for x in report["review_queue"]],
                         [("regression", 1), ("persistent_error", 2), ("format_only", 1)])
        self.assertFalse(report["training_authorized"] or report["qualification_pass"])
        for private in ("hidden", "private prompt", "secret output", "YES"):
            self.assertNotIn(private, json.dumps(report))
        outputs["base"].pop()
        with self.assertRaises(ValueError):
            diagnose(rows, outputs, grade)

    def test_no_review_for_exact(self):
        rows = [dict(id="a", expected="3", domain="math", language="en")]
        answer = [dict(id="a", raw="3")]
        report = diagnose(rows, dict(base=answer, adapted=answer), grade)
        self.assertEqual(report["review_queue"], [])
