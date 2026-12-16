"""Offline cumulative retention gate. No model execution or authorization."""
import hashlib
import json
import re
from copy import deepcopy

TRAINING_ENABLED = False


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def check_hash(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value):
        raise ValueError('Invalid SHA-256')


class Retention:
    def __init__(self, rows, grader, initial, base, patience=3):
        check_hash(initial); check_hash(base)
        if not rows or len({r['id'] for r in rows}) != len(rows) or any(r['split'] != 'feedback' for r in rows):
            raise ValueError('Expected unique feedback rows')
        if type(patience) is not int or not 1 <= patience <= 10:
            raise ValueError('Invalid patience')
        self.rows = deepcopy(rows); self.suite = digest(self.rows); self.grader = grader
        self.base = base; self.selected = initial; self.patience = patience
        self.protected = set(); self.known = {}; self.history = []
        self.pending = False; self.stopped = False; self.stale = 0

    def observe(self, report):
        if self.pending or self.stopped or digest(self.rows) != self.suite:
            raise ValueError('Gate blocked or suite changed')
        adapter = report['adapter_sha256']; check_hash(adapter)
        if report['base_sha256'] != self.base or report['suite_sha256'] != self.suite:
            raise ValueError('Wrong base or suite')
        records = report['records']
        if not isinstance(records, list) or len(records) != len(self.rows):
            raise ValueError('Incomplete evidence')
        if not self.history and adapter != self.selected:
            raise ValueError('Wrong baseline')
        scores = set(); outputs = []
        for row, record in zip(self.rows, records):
            if record.get('id') != row['id'] or record.get('completed') is not True or not isinstance(record.get('output'), str) or len(record['output']) > 4096:
                raise ValueError('Invalid observation')
            outputs.append(record['output'])
            ok = self.grader(deepcopy(row), record['output'])
            if type(ok) is not bool:
                raise ValueError('Invalid grade')
            if ok: scores.add(row['id'])
        fingerprint = digest(outputs)
        if adapter in self.known and self.known[adapter] != fingerprint:
            raise ValueError('Inconsistent repeated observation')
        lost = self.protected - scores; gained = scores - self.protected
        accepted = not self.history or (not lost and bool(gained))
        if accepted:
            self.selected = adapter; self.protected |= scores; self.stale = 0
        else:
            self.stale += 1
        self.pending = adapter != self.selected
        self.stopped = self.stale >= self.patience
        self.known[adapter] = fingerprint
        event = dict(accepted=accepted, lost=sorted(lost), gained=sorted(gained), protected=len(self.protected), selected=self.selected, restore_required=self.pending, stopped=self.stopped)
        self.history.append(deepcopy(event))
        return event

    def acknowledge_restore(self, adapter, base, optimizer_reset):
        if not self.pending or adapter != self.selected or base != self.base or optimizer_reset is not True:
            raise ValueError('Restoration not verified')
        self.pending = False

    def manifest(self):
        return dict(suite_sha256=self.suite, selected=self.selected, protected=len(self.protected), restore_pending=self.pending, stopped=self.stopped, history=deepcopy(self.history), training_enabled=False, neural_retention_verified=False, release_ready=False)


def corrective_suite():
    from . import sapiens_v7_format_mastery, sapiens_v7_grounding, sapiens_v7_logic, sapiens_v7_calculation, sapiens_v7_uncertainty
    modules = (sapiens_v7_format_mastery, sapiens_v7_grounding, sapiens_v7_logic, sapiens_v7_calculation, sapiens_v7_uncertainty)
    rows = []; graders = {}
    for module in modules:
        module.audit(); graders[module.VERSION] = module.grade
        rows.extend(r for r in module.corpus() if r['split'] == 'feedback')
    if len(rows) != 208 or len({r['id'] for r in rows}) != 208:
        raise ValueError('Unexpected corrective coverage')
    def grade(row, output):
        return graders[row['version']](row, output)['correct']
    return rows, grade
