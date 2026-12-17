import copy
import json
import unittest

from tools.athena_breakdown import breakdown, validate


def grade(answer, expected):
    return dict(strict=answer == expected, semantic=answer.lower() == expected.lower())


class BreakdownTests(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id="private-" + lang, language=lang, domain="math", group="private",
                          expected="SECRET") for lang in ("fr", "en")]
        self.outputs = dict(base=[dict(id="private-en", raw="SECRET"), dict(id="private-fr", raw="x")],
                            adapted=[dict(id="private-fr", raw="secret"), dict(id="private-en", raw="x")])

    def test_cancelled_changes(self):
        result = breakdown(self.rows, self.outputs, grade)
        self.assertEqual(result["semantic"]["all"]["delta_pp"], 0)
        self.assertEqual(result["semantic"]["math/fr"]["gained"], 1)
        self.assertEqual(result["semantic"]["en"]["lost"], 1)
        self.assertEqual(result["strict"]["fr"]["gained"], 0)
        self.assertEqual(result["both_languages_semantic"]["both_wrong"], 1)
        for private in ("private", "secret", "SECRET"):
            self.assertNotIn(private, json.dumps(result))
        self.assertFalse(result["training_authorized"] or result["qualification_pass"])

    def test_missing_translation(self):
        with self.assertRaisesRegex(ValueError, "missing translation"):
            breakdown(self.rows[:1], {k: [x for x in v if x["id"] == "private-fr"]
                                      for k, v in self.outputs.items()}, grade)

    def test_duplicate(self):
        self.outputs["base"][0] = self.outputs["base"][1]
        with self.assertRaisesRegex(ValueError, "duplicated"):
            breakdown(self.rows, self.outputs, grade)

    def test_receipt_and_drift(self):
        model = dict(revision="rev", adapter_sha256="hash", base_hashes={"a": "b"},
                     integrity_pass=True, capsule_verified_here=True)
        identity = dict(model_evidence=model, suite_sha256="suite", runtime={"gpu": "mock"})
        report = dict(**model, journal_identity=identity, suite_sha256="suite", runtime=identity["runtime"],
                      inference_complete=True, journal_complete=True, anchor_verified=True,
                      training_started=False, qualification_pass=False, journal_head="head")
        state = dict(complete=True, anchor_verified=True, head="head", outputs=self.outputs,
                     seconds=dict(base=[1, 2], adapted=[3, 4]))
        for phase in self.outputs:
            report[phase + "_outputs"] = self.outputs[phase]
            report[phase + "_seconds"] = state["seconds"][phase]
        args = (state, "suite", "rev", "hash", {"a": "b"})
        validate(report, *args)
        for key, value in (("journal_head", "x"), ("runtime", {}), ("adapter_sha256", "x"),
                           ("base_seconds", [2, 1]), ("adapted_outputs", []), ("training_started", True),
                           ("anchor_verified", 1), ("error", "failed"), ("journal_complete", False)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                validate({**report, key: value}, *args)
        bad = copy.deepcopy(report)
        bad["journal_identity"]["model_evidence"]["base_hashes"] = {}
        with self.assertRaises(ValueError):
            validate(bad, *args)
