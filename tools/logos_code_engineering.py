"""In-memory, atomic project edits. No target code execution or filesystem writes."""
import ast
import hashlib
from pathlib import PurePosixPath

MAX_FILES = 2000
MAX_BYTES = 8 * 1024 * 1024


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def validate_path(name):
    if not isinstance(name, str) or not name or '\\' in name or ':' in name:
        raise ValueError('invalid path')
    p = PurePosixPath(name)
    if not p.parts or p.is_absolute() or p.as_posix() != name or any(x in ('.', '..') or x.startswith('.') for x in p.parts):
        raise ValueError('invalid or hidden path')
    if any(ord(c) < 32 for c in name):
        raise ValueError('control character in path')


def validate_project(files):
    if len(files) > MAX_FILES:
        raise ValueError('file count limit')
    total = 0
    folded = set()
    for name, text in files.items():
        validate_path(name)
        key = name.casefold()
        if key in folded:
            raise ValueError('case-insensitive path collision')
        folded.add(key)
        if not isinstance(text, str):
            raise ValueError('text files only')
        total += len(text.encode('utf-8'))
    if total > MAX_BYTES:
        raise ValueError('project size limit')
    for name in folded:
        if any(str(p) in folded for p in PurePosixPath(name).parents):
            raise ValueError('file-directory collision')


def apply_plan(files, edits):
    """Return a new project and audit; an invalid edit never mutates input.

    Each edit contains path, expected_sha256 (None for creation), and
    content (None for deletion). Existing files require exact hashes.
    """
    validate_project(files)
    if not 1 <= len(edits) <= 100:
        raise ValueError('edit count limit')
    result = dict(files)
    seen, audit = set(), []
    for edit in edits:
        if set(edit) != {'path', 'expected_sha256', 'content'}:
            raise ValueError('invalid edit schema')
        path, expected, content = (edit[k] for k in ('path', 'expected_sha256', 'content'))
        validate_path(path)
        if path.casefold() in seen:
            raise ValueError('duplicate edit')
        seen.add(path.casefold())
        old = files.get(path)
        if expected != (digest(old) if old is not None else None):
            raise ValueError('stale base: ' + path)
        if content is None:
            if old is None:
                raise ValueError('cannot delete missing file')
            del result[path]
        else:
            if not isinstance(content, str):
                raise ValueError('text files only')
            if path.endswith('.py'):
                ast.parse(content, filename=path)
            result[path] = content
        audit.append({'path': path, 'before': expected,
                      'after': None if content is None else digest(content)})
    validate_project(result)
    return result, {'edits': audit, 'static_check_passed': True,
                    'runtime_verified': False, 'ready_for_release': False}
