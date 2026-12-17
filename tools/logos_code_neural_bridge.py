"""Bounded model proposal interface; the model cannot certify or execute code."""
import json
from logos_code_agents import ROLES
from logos_code_engineering import validate_path, digest
from logos_code_integration import project_digest, prepare_repair

MAX_CONTEXT = 65536
MAX_REPLY = 65536
EDIT_ROLES = ('CODER', 'DEBUGGER', 'OPTIMIZER')


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate JSON key')
        obj[key] = value
    return obj


def request(files, role, task, selected, writable=()):
    if role not in ROLES or role == 'TESTER':
        raise ValueError('tester requires external trusted execution')
    if not isinstance(task, str) or not task.strip() or len(task) > 4096:
        raise ValueError('invalid task')
    base = project_digest(files)
    selected, writable = tuple(selected), tuple(writable)
    if len(selected) > 32 or len(writable) > 32:
        raise ValueError('too many paths')
    if len(set(selected)) != len(selected) or len(set(writable)) != len(writable):
        raise ValueError('duplicate paths')
    for path in selected + writable:
        validate_path(path)
    if any(p not in files for p in selected):
        raise ValueError('unknown context file')
    if any(p in files and p not in selected for p in writable):
        raise ValueError('existing edit target must be in context')
    if writable and role not in EDIT_ROLES:
        raise ValueError('role cannot edit')
    payload = {'role': role, 'task': task, 'base_sha256': base,
               'files': {p: files[p] for p in sorted(selected)},
               'writable': {p: digest(files[p]) if p in files else None for p in sorted(writable)},
               'output_schema': {'role': role, 'base_sha256': base, 'notes': 'text', 'edits': []}}
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    if len(text.encode('utf-8')) > MAX_CONTEXT:
        raise ValueError('context budget exceeded')
    return payload, text


def propose(files, role, task, selected, writable, backend):
    """Call a caller-approved text backend once. No model loading or tools here."""
    payload, text = request(files, role, task, selected, writable)
    raw = backend(text)
    if not isinstance(raw, str) or len(raw.encode('utf-8')) > MAX_REPLY:
        raise ValueError('reply budget exceeded')
    reply = json.loads(raw, object_pairs_hook=unique_object)
    if not isinstance(reply, dict) or set(reply) != {'role', 'base_sha256', 'notes', 'edits'}:
        raise ValueError('invalid reply schema')
    if reply['role'] != role or reply['base_sha256'] != payload['base_sha256']:
        raise ValueError('reply role or base mismatch')
    if project_digest(files) != payload['base_sha256']:
        raise ValueError('project changed during proposal')
    if not isinstance(reply['notes'], str) or len(reply['notes']) > 8192:
        raise ValueError('invalid notes')
    edits = reply['edits']
    if not isinstance(edits, list) or len(edits) > 32 or (edits and role not in EDIT_ROLES):
        raise ValueError('invalid edits for role')
    for e in edits:
        if not isinstance(e, dict) or set(e) != {'path', 'expected_sha256', 'content'}:
            raise ValueError('invalid edit schema')
        path = e['path']
        if not isinstance(path, str) or path not in payload['writable'] or e['expected_sha256'] != payload['writable'][path]:
            raise ValueError('unauthorized or stale edit')
    candidate, report = prepare_repair(files, edits) if edits else (dict(files), None)
    return candidate, {'role': role, 'notes': reply['notes'], 'static_report': report,
                       'runtime_verified': False, 'ready_for_release': False}
