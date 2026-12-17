"""Offline paired LOGOS pilot audit; no training, network or promotion."""
import argparse
import collections
import json
import re
import unittest

def scores(output, expected):
    if type(expected) is not int or expected < 0 or not isinstance(output, str):
        raise ValueError("expected nonnegative integer and text")
    lines = output.strip().splitlines()
    last = lines[-1].strip() if lines else ""
    strict = last == str(expected)
    match = re.fullmatch(r"([0-9]+)\.?", last)
    numeric = bool(match and match[1].lstrip("0") == str(expected).lstrip("0"))
    return strict, numeric

def audit(report):
    before, after = report["before"], report["after"]
    if not before or len(before) != len(after) or len(before) != report["test_count"]:
        raise ValueError("invalid paired counts")
    ids = set()
    domains = collections.defaultdict(lambda: dict(n=0, before_strict=0, after_strict=0,
        before_numeric=0, after_numeric=0, improved=0, regressed=0))
    for a, b in zip(before, after):
        key = a["question_sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", key) or key in ids or any(a[k] != b[k] for k in ("question_sha256","domain","expected")):
            raise ValueError("invalid or duplicate pair")
        ids.add(key)
        x, y = scores(a["output"], a["expected"]), scores(b["output"], b["expected"])
        if type(a["correct"]) is not bool or type(b["correct"]) is not bool or (x[0], y[0]) != (a["correct"], b["correct"]):
            raise ValueError("strict score disagrees with original report")
        d = domains[a["domain"]]
        d["n"] += 1
        for label, value in zip(("before_strict","before_numeric","after_strict","after_numeric"), (*x,*y)):
            d[label] += int(value)
        d["improved"] += int(not x[1] and y[1])
        d["regressed"] += int(x[1] and not y[1])
    total = {k: sum(d[k] for d in domains.values()) for k in next(iter(domains.values()))}
    return {"total":total,"domains":dict(domains),"promotion":False,
            "scope":"final numeric answer and format only; no reasoning or independent qualification"}

class Tests(unittest.TestCase):
    def test_format(self):
        self.assertEqual(scores("proof\n30.",30),(False,True))
        self.assertEqual(scores("proof\n30",30),(True,True))
        self.assertEqual(scores("proof\n31",30),(False,False))
        self.assertEqual(scores("30 or 31",30),(False,False))
        self.assertEqual(scores("",30),(False,False))
        self.assertEqual(scores("0.",0),(False,True))
    def test_pairs(self):
        a={"question_sha256":"a"*64,"domain":"math","expected":30,"output":"29","correct":False}
        b=dict(a, output="30.")
        r={"before":[a],"after":[b],"test_count":1}
        self.assertEqual(audit(r)["total"]["improved"],1)
        self.assertFalse(audit(r)["promotion"])
        with self.assertRaises(ValueError): audit(dict(r,after=[dict(b,expected=29)]))
        with self.assertRaises(ValueError): audit(dict(r,after=[dict(b,correct=True)]))
        with self.assertRaises(ValueError): audit(dict(r,before=[a,a],after=[b,b],test_count=2))

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("report",nargs="?")
    args=p.parse_args()
    if args.report:
        with open(args.report,encoding="utf-8") as f:
            print(json.dumps(audit(json.load(f)),ensure_ascii=False,indent=2))
    else:
        unittest.main(argv=["audit"])
