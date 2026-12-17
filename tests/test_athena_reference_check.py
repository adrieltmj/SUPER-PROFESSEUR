"""Synthetic fixtures only. No private evaluation rows required."""
import unittest

from tools.athena_reference_check import solve, verify


class ReferenceTests(unittest.TestCase):
    def test_known_results(self):
        cases = [
            ("inclusion_exclusion", [12, 2, 4], "6"),
            ("resistive_network", [1, 3, 3], "5/2"),
            ("neutralization", [100, 2, 100, 5], "-3/10"),
            ("conditional_dice", [2, 3, 2], "1/3"),
            ("lru_cache", [2, [1, 2, 1, 3, 1, 2]], "4"),
            ("weighted_median", [[8, 2], [2, 2]], "5"),
            ("weighted_median", [[1, 9], [1, 2]], "9"),
            ("finite_logic", [3, 2, 0], "YES"),
            ("finite_logic", [3, 2, 1], "NO"),
            ("finite_logic", [3, 3, 1], "YES"),
            ("missing_measurement", [1, 3, 0], "UNKNOWN"),
            ("missing_measurement", [1, 3, 1], "9/2"),
        ]
        for family, params, expected in cases:
            with self.subTest(family=family, params=params):
                self.assertEqual(str(solve(family, params)), expected)

    def test_matching_translations_can_both_be_wrong(self):
        families = [
            ("inclusion_exclusion", [8, 2, 4]), ("resistive_network", [5, 3, 3]),
            ("neutralization", [1, 2, 3, 4]), ("conditional_dice", [2, 3, 2]),
            ("lru_cache", [1, [3, 3]]), ("weighted_median", [[1], [1]]),
            ("finite_logic", [2, 1, 0]), ("missing_measurement", [1, 1, 0]),
        ]
        rows = [dict(id=f"{i}-{lang}", group=i, domain=i//12, family=f,
                     parameters=p, expected=str(solve(f, p)), language=lang,
                     prompt=f"synthetic {lang} {i}", partition="baseline_only")
                for i in range(96) for f, p in [families[i//12]] for lang in ("fr", "en")]
        self.assertEqual(verify(rows)["references_checked"], 192)
        rows[0]["expected"] = rows[1]["expected"] = "999"
        with self.assertRaisesRegex(ValueError, "reference mismatch"):
            verify(rows)

    def test_unknown_family(self):
        with self.assertRaises(ValueError):
            solve("unrecognized", [])
