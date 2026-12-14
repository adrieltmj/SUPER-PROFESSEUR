"""T. INFINITY 199: transactional local software bundle registry.

Only opaque bundles are stored; no extraction, execution, network, or installer
integration. The operator must obtain expected SHA-256 from a trusted source
and perform health checks outside this registry. Not a signature verifier.
No model or learner data is read or changed.
"""
from contextlib import contextmanager
import hashlib
import hmac
import re
import sqlite3

MAX_BUNDLE_BYTES = 8 * 1024 * 1024
MAX_VERSIONS = 8

def _version(value):
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value):
        raise ValueError("Invalid version")
    return value

def _digest(value):
    if type(value) is not str or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("Invalid SHA-256")
    return value

def _verify(blob, digest):
    if type(blob) is not bytes or not 1 <= len(blob) <= MAX_BUNDLE_BYTES:
        raise ValueError("Invalid bundle size")
    if not hmac.compare_digest(hashlib.sha256(blob).hexdigest(), _digest(digest)):
        raise ValueError("Bundle integrity mismatch")

class Registry:
    """Trusted local operator only; one SQLite file, bounded immutable bundles."""
    def __init__(self, path):
        self.path = str(path)
        if self.path in {"", ":memory:"}:
            raise ValueError("Persistent registry path required")
        with self._transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS releases(version TEXT PRIMARY KEY, digest TEXT NOT NULL, bundle BLOB NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY CHECK(id=1), active TEXT REFERENCES releases(version), stable TEXT REFERENCES releases(version))")
            db.execute("INSERT OR IGNORE INTO state(id,active,stable) VALUES(1,NULL,NULL)")

    @contextmanager
    def _transaction(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _state(db):
        return db.execute("SELECT active,stable FROM state WHERE id=1").fetchone()

    @staticmethod
    def _read(db, version):
        row = db.execute("SELECT digest,bundle FROM releases WHERE version=?", (version,)).fetchone()
        if row is None:
            raise ValueError("Unknown version")
        digest, blob = row
        _verify(blob, digest)
        return digest, blob

    def stage(self, version, bundle, *, expected_sha256):
        version = _version(version)
        _verify(bundle, expected_sha256)
        with self._transaction() as db:
            existing = db.execute("SELECT digest FROM releases WHERE version=?", (version,)).fetchone()
            if existing is not None:
                digest, stored = self._read(db, version)
                if digest != expected_sha256 or stored != bundle:
                    raise ValueError("Version already exists with different content")
                return
            if db.execute("SELECT COUNT(*) FROM releases").fetchone()[0] >= MAX_VERSIONS:
                raise ValueError("Registry capacity reached")
            db.execute("INSERT INTO releases(version,digest,bundle) VALUES(?,?,?)",
                       (version,expected_sha256,bundle))

    def bootstrap(self, version, *, health_confirmed=False):
        version = _version(version)
        if health_confirmed is not True:
            raise PermissionError("Explicit external health confirmation required")
        with self._transaction() as db:
            if self._state(db) != (None,None):
                raise RuntimeError("Already initialized")
            self._read(db,version)
            db.execute("UPDATE state SET active=?,stable=? WHERE id=1",(version,version))

    def activate(self, version, *, approved=False):
        version = _version(version)
        if approved is not True:
            raise PermissionError("Explicit operator approval required")
        with self._transaction() as db:
            active, stable = self._state(db)
            if stable is None or active != stable:
                raise RuntimeError("Initialize or resolve pending version first")
            if version == stable:
                raise ValueError("Version is already stable")
            self._read(db,stable)
            self._read(db,version)
            db.execute("UPDATE state SET active=? WHERE id=1",(version,))

    def confirm(self, version, *, health_confirmed=False):
        version = _version(version)
        if health_confirmed is not True:
            raise PermissionError("Explicit external health confirmation required")
        with self._transaction() as db:
            active, stable = self._state(db)
            if active != version or active == stable:
                raise RuntimeError("No matching pending version")
            self._read(db,active)
            db.execute("UPDATE state SET stable=? WHERE id=1",(active,))

    def recover_pending(self):
        """Explicit startup recovery hook; returns whether a pending pointer was reverted."""
        with self._transaction() as db:
            active, stable = self._state(db)
            if active == stable:
                return False
            self._read(db,stable)
            db.execute("UPDATE state SET active=stable WHERE id=1")
            return True

    def active_bundle(self):
        with self._transaction() as db:
            active, _ = self._state(db)
            if active is None:
                raise RuntimeError("No active version")
            digest, blob = self._read(db,active)
            return {"version":active,"sha256":digest,"bundle":blob}

    def status(self):
        with self._transaction() as db:
            active, stable = self._state(db)
            versions = [r[0] for r in db.execute("SELECT version FROM releases ORDER BY version")]
            return {"active":active,"stable":stable,"pending":active!=stable,
                    "versions":versions,"installer_integrated":False,"signature_verified":False}
