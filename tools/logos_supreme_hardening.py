"""Durable dual proof ledger and local model provenance checks; no execution."""
import hashlib
import hmac
import json
import os
import sqlite3
import stat
from contextlib import closing
from pathlib import Path
from logos_code_execution_policy import canonical, require_sha, verify_evidence
from logos_supreme_execution import verify_attestation


def verify_bundle(bundle, verifier_key, auditor_key, runtime):
    if not isinstance(bundle, dict) or set(bundle) != {'job', 'record', 'tag', 'audit', 'audit_tag'}:
        raise ValueError('invalid proof bundle')
    if verifier_key == auditor_key:
        raise ValueError('separate keys required')
    result = verify_evidence(bundle['job'], bundle['record'], bundle['tag'], verifier_key, set())
    audit = verify_attestation(bundle['job'], bundle['record'], bundle['audit'], bundle['audit_tag'], auditor_key, runtime)
    return {**result, 'isolation_attestation_sha256': audit}


def store_bundle(path, bundle, verifier_key, auditor_key, runtime):
    result = verify_bundle(bundle, verifier_key, auditor_key, runtime)
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS proofs (nonce TEXT PRIMARY KEY, payload TEXT NOT NULL)')
        try:
            db.execute('INSERT INTO proofs VALUES (?,?)', (bundle['job']['nonce'], canonical(bundle).decode()))
        except sqlite3.IntegrityError as exc:
            raise ValueError('proof nonce already recorded') from exc
    return result


def read_bundle(path, nonce, verifier_key, auditor_key, runtime):
    require_sha(nonce)
    try:
        with closing(sqlite3.connect(Path(path).absolute().as_uri()+'?mode=ro', uri=True, timeout=5)) as db:
            row = db.execute('SELECT payload FROM proofs WHERE nonce=?', (nonce,)).fetchone()
    except sqlite3.Error as exc:
        raise ValueError('audit ledger unreadable') from exc
    if row is None:
        raise ValueError('proof not found')
    bundle = json.loads(row[0])
    if bundle['job']['nonce'] != nonce:
        raise ValueError('proof nonce mismatch')
    return verify_bundle(bundle, verifier_key, auditor_key, runtime)


def provenance_message(manifest):
    return b'logos-local-provenance-v1\0' + canonical(manifest)


def file_identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def fingerprint(path):
    """Stream a regular file; reject symlinks at the final component and changes during hashing."""
    if not hasattr(os, 'O_NOFOLLOW'):
        raise ValueError('no-follow file support required')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 4 <= before.st_size <= 64*1024**3:
            raise ValueError('invalid GGUF file size or type')
        if stream.read(4) != b'GGUF':
            raise ValueError('GGUF header required')
        digest = hashlib.sha256(b'GGUF')
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
        if file_identity(before) != file_identity(os.fstat(stream.fileno())):
            raise ValueError('model file changed during hashing')
    if file_identity(before) != file_identity(os.stat(path, follow_symlinks=False)):
        raise ValueError('model path changed')
    return digest.hexdigest(), file_identity(before)


def verify_provenance(path, manifest, tag, key, archive_digest, server_digest):
    """Require signed conversion provenance and actual file hash; not weight equivalence."""
    if not isinstance(manifest, dict) or set(manifest) != {'archive_sha256', 'server_sha256', 'gguf_sha256', 'converter_sha256', 'tokenizer_sha256'}:
        raise ValueError('invalid conversion manifest')
    for value in (*manifest.values(), tag, archive_digest, server_digest):
        require_sha(value)
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('invalid conversion reviewer key')
    expected = hmac.new(key, provenance_message(manifest), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError('unauthenticated conversion manifest')
    if manifest['archive_sha256'] != archive_digest or manifest['server_sha256'] != server_digest:
        raise ValueError('conversion scope mismatch')
    digest, identity = fingerprint(path)
    if digest != manifest['gguf_sha256']:
        raise ValueError('GGUF fingerprint mismatch')
    return identity
