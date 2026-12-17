"""Read-only static repair workflow; no model invocation or code execution."""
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
    new_cycles = [c for c in cycles(new_graph) if tuple(c) not in old_cycles]
    removed = old_graph.keys() - new_graph.keys()
    removed_imports = sorted([source, target] for source, targets in
                             after['unresolved_or_external'].items()
                             for target in targets if target in removed)
    warnings = {'syntax_or_import_errors': after['errors'],
                'new_cycles': new_cycles, 'removed_local_imports': removed_imports}
    digest = project_digest(candidate)
    state = advance(advance(start(base), 'ARCHITECT', base), 'CODER', digest)
    return candidate, {'base_sha256': base, 'candidate_sha256': digest,
                       'diagnosis': diagnosis, 'edit_audit': audit,
                       'affected_modules': sorted(affected), 'warnings': warnings,
                       'static_gate_passed': not any(warnings.values()),
                       'workflow_stage': state.stage, 'runtime_verified': False,
                       'ready_for_release': False}
