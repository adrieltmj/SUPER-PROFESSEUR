"""Only synthetic fixtures. Private archives never enter CI."""
import hashlib
import json
import unittest
from pathlib import Path

from tools.athena_receipt import check_suite, partitions, pinned, shape, verify_report


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.raw = json.dumps(["dev", "a", "q", "x", ["p", "s", "m", 6, 2]]).encode()
        self.report = dict(comparison_pass=True, official_backend_verified=True,
                           mismatches=[], training_authorized=False, training_executed=False,
                           qualification_pass=False, corpus_sha256=hashlib.sha256(self.raw).hexdigest(),
                           partitions={"dev": dict(rows=1, matched=1, tokens=6, supervised_tokens=2,
                                       sequence_commitment=hashlib.sha256(b"a:s\n").hexdigest())})
        self.rows = [dict(id=f"{i}-{lang}", group=i, language=lang, domain=i//12,
                          partition="baseline_only", prompt=f"{lang} {i}", family="demo",
                          parameters=[i], expected=str(i))
                     for i in range(96) for lang in ("fr", "en")]

    def test_consistent(self):
        self.assertEqual(verify_report(self.raw, self.report), 1)
        self.assertEqual(check_suite(self.rows, set()), 96)

    def test_changed_snapshot(self):
        with self.assertRaises(ValueError):
            pinned(Path(__file__), "0" * 64)

    def test_duplicate_corpus_id(self):
        with self.assertRaises(ValueError):
            partitions(self.raw + b"\n" + self.raw)

    def test_report_drift(self):
        for key, value in [("comparison_pass", 1), ("official_backend_verified", False),
                           ("mismatches", ["x"]), ("training_authorized", True),
                           ("qualification_pass", True), ("training_executed", True),
                           ("corpus_sha256", ""), ("partitions", {})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_report(self.raw, {**self.report, key: value})

    def test_bad_pair_or_split(self):
        for key, value in [("language", "en"), ("expected", "wrong"), ("parameters", []),
                           ("partition", "train"), ("id", "0-en"), ("domain", 5)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_suite([{**self.rows[0], key: value}] + self.rows[1:], set())

    def test_missing_translation(self):
        with self.assertRaises(ValueError):
            check_suite(self.rows[:-1], set())

    def test_template_overlap(self):
        with self.assertRaises(ValueError):
            check_suite(self.rows, {shape("  FR  ４２ ")})
