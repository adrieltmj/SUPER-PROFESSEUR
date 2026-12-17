"""Bounded static diagnosis of Python traceback text; no code execution or writes."""
import ast
import re
from pathlib import PurePosixPath

FRAME = re.compile(r'^\s*File "([^"\n]+)", line ([1-9][0-9]*)(?:, in (.*))?\s*$')
EXCEPTION = re.compile(r'^([\w.]+(?:Error|Exception)|KeyboardInterrupt|SystemExit)(?::\s*(.*))?$')
HINTS = {
    'TypeError': 'Check argument types and callable signatures.',
    'KeyError': 'Check mapping keys and missing-value behavior.',
    'IndexError': 'Check index bounds and empty inputs.',
    'AttributeError': 'Check object type, initialization and attribute name.',
    'ZeroDivisionError': 'Check the denominator and zero-input contract.',
    'ModuleNotFoundError': 'Check import paths and declared dependencies.',
    'ImportError': 'Check exported names and circular imports.',
    'ValueError': 'Check input validation and conversion constraints.',
    'NameError': 'Check spelling, scope and initialization.',
    'SyntaxError': 'Inspect the reported line and preceding syntax.',
}


def diagnose(trace, sources):
    if not isinstance(trace, str) or len(trace) > 65536 or len(sources) > 2000:
        raise ValueError('input limit')
    local = {}
    for name, code in sources.items():
        p = PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or '\\' in name or p.as_posix() != name or p.suffix != '.py':
            raise ValueError('invalid source path')
        if not isinstance(code, str) or len(code) > 262144:
            raise ValueError('invalid source text')
        local[name] = code
    frames = []
    exception = None
    for line in trace.splitlines():
        m = FRAME.fullmatch(line)
        if m:
            path, number, func = m.groups()
            if len(number) > 9:
                continue
            path = path.replace('\\', '/')
            candidates = [n for n in local if path == n or path.endswith('/' + n)]
            # Never choose between ambiguous suffix matches.
            frames.append({'file': candidates[0] if len(candidates) == 1 else None,
                           'line': int(number), 'function': func})
        elif (m := EXCEPTION.fullmatch(line)):
            exception = m.group(1).rsplit('.', 1)[-1]
    target = next((f for f in reversed(frames) if f['file'] is not None), None)
    valid = bool(target and target['line'] <= len(local[target['file']].splitlines()))
    if not valid:
        target = None
    syntax = []
    for name, code in sorted(local.items()):
        try:
            ast.parse(code, filename=name)
        except SyntaxError as exc:
            syntax.append({'file': name, 'line': exc.lineno, 'kind': 'SyntaxError'})
    return {'exception': exception, 'target': target, 'syntax_errors': syntax,
            'hint': HINTS.get(exception, 'Reproduce the failure and inspect its contract.'),
            'plan': ['reproduce_with_failing_test', 'inspect_contract_and_dependencies',
                     'propose_minimal_patch', 'run_regression_tests_in_isolation'],
            'verified_fix': False}
