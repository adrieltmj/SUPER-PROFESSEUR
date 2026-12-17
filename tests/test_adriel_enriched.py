import ast
from collections import Counter
from fractions import Fraction
import json
import operator
from pathlib import Path
import re
import statistics
import tempfile
import unittest
from tools.adriel_enriched import assemble, variants, TARGETS


def arithmetic(node):
    if isinstance(node,ast.Constant) and type(node.value) is int:
        return Fraction(node.value)
    operations = {ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
    if not isinstance(node,ast.BinOp) or type(node.op) not in operations:
        raise ValueError('Invalid arithmetic')
    return operations[type(node.op)](arithmetic(node.left),arithmetic(node.right))


class Enrichment(unittest.TestCase):
    def test_answers(self):
        counts = Counter()
        verdicts = Counter()
        for r,expression,answer in variants():
            q,reply = [m['content'] for m in r['messages'][1:]]
            counts[r['target'].split(':')[0]]+=1
            self.assertEqual(arithmetic(ast.parse(expression,mode='eval').body),answer)
            if r['target']=='biology:4':
                self.assertEqual(statistics.median(map(int,re.findall(r'\d+',q.splitlines()[0]))),answer)
            if r['kind']=='audit':
                proposal = int(re.search(r'propose (\d+)',q).group(1))
                verdicts[proposal==answer]+=1
                self.assertEqual(reply.startswith('Le résultat est correct.'),proposal==answer)
            if r['kind']=='hint':
                self.assertNotIn(' = ',reply)
            else:
                self.assertIn(f'= {answer} ',reply)
        self.assertEqual(counts,Counter({t.split(':')[0]:12 for t in TARGETS}))
        self.assertEqual(verdicts,{True:108,False:108})

    def test_export(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'one'
            report = assemble(path)
            self.assertEqual(report,assemble(Path(temp)/'two'))
            rows = [json.loads(s) for s in (path/'candidate.jsonl').read_text(encoding='utf8').splitlines()]
            self.assertEqual(len(rows),678)
            self.assertEqual(set(TARGETS),{r['target'] for r in rows})
            self.assertEqual(len({r['id'] for r in rows}),678)
            with self.assertRaises(FileExistsError):
                assemble(path)
