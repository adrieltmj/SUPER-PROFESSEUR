"""Read-only static repair workflow; no model invocation or code execution."""
import ast
import hashlib
import json
from pathlib import PurePosixPath

from logos_code_architecture import analyze, cycles, impact
from logos_code_debugger import diagnose
from logos_code_engineering import apply_plan, validate_project
from logos_code_agents import start, advance


def project_digest(files):
    validate_project(files)
    encoded = json.dumps(files, sort_keys=True, ensure_ascii=False,
                         separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def python_files(files):
    return {p: text for p, text in files.items() if p.endswith('.py')}


def module_name(path):
    parts = list(PurePosixPath(path).with_suffix('').parts)
    if parts[-1] == '__init__':
        parts.pop()
    return '.'.join(parts)


def removed_references(sources, removed):
    """Conservative warning for imports referring to a removed local module."""
    findings = set()
    for path, text in sources.items():
        source = module_name(path)
        package = source if path.endswith('/__init__.py') else source.rpartition('.')[0]
        try:
            tree = ast.parse(text, filename=path)
        except SyntaxError:
            continue

        def flag(name, parents=True):
            parts = name.split('.') if name else []
            targets = ('.'.join(parts[:i]) for i in range(1, len(parts)+1)) if parents else (name,)
            for target in targets:
                if target in removed:
                    findings.add((source, target))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    flag(alias.name)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ''
                if node.level:
                    parts = package.split('.') if package else []
                    if node.level > len(parts):
                        continue
                    base = '.'.join(parts[:len(parts)-node.level+1] + ([base] if base else []))
                flag(base)
                for alias in node.names:
                    if alias.name != '*':
                        flag('.'.join(filter(None, (base, alias.name))), parents=False)
    return [list(pair) for pair in sorted(findings)]


def context_errors(sources):
    """Check Python language constraints without executing code or writing bytecode."""
    findings = {}
    for path, text in sources.items():
        try:
            compile(text, path, 'exec', dont_inherit=True)
        except (SyntaxError, ValueError) as exc:
            findings[module_name(path)] = 'line {}: {}'.format(
                getattr(exc, 'lineno', None), getattr(exc, 'msg', 'invalid source'))
    return findings


def prepare_repair(files, edits, traceback_text=''):
    """Build a candidate and test plan, without mutating the original project.

    Static warnings require review; no runtime pass or release is asserted.
    """
    base = project_digest(files)
    before = analyze(python_files(files))
    diagnosis = diagnose(traceback_text, python_files(files))
    candidate, audit = apply_plan(files, edits)
    after = analyze(python_files(candidate))
    old_graph, new_graph = before['dependencies'], after['dependencies']
    changed = {module_name(e['path']) for e in audit['edits']
               if e['path'].endswith('.py') and e['before'] != e['after']}
    affected = set(impact(old_graph, changed & old_graph.keys()))
    affected.update(impact(new_graph, changed & new_graph.keys()))
    old_cycles = {tuple(c) for c in cycles(old_graph)}
    candidate_cycles = cycles(new_graph)
    new_cycles = [c for c in candidate_cycles if tuple(c) not in old_cycles]
    # Even an unchanged strongly connected component can acquire new cyclic edges.
    cyclic_edges = sorted([source, target] for component in candidate_cycles
                          for source in component for target in new_graph[source]
                          if target in component and target not in old_graph.get(source, []))
    removed = old_graph.keys() - new_graph.keys()
    removed_imports = removed_references(python_files(candidate), removed)
    warnings = {'syntax_or_import_errors': {**after['errors'], **context_errors(python_files(candidate))},
                'new_cycles': new_cycles, 'new_cyclic_edges': cyclic_edges,
                'removed_local_imports': removed_imports}
    digest = project_digest(candidate)
    state = advance(advance(start(base), 'ARCHITECT', base), 'CODER', digest)
    return candidate, {'base_sha256': base, 'candidate_sha256': digest,
                       'diagnosis': diagnosis, 'edit_audit': audit,
                       'affected_modules': sorted(affected), 'warnings': warnings,
                       'static_gate_passed': not any(warnings.values()),
                       'workflow_stage': state.stage,
                       'next_action': 'review_static_warnings' if any(warnings.values()) else 'run_isolated_tests',
                       'runtime_verified': False,
                       'ready_for_release': False}
