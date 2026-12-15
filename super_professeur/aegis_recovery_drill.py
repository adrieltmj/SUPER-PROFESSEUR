"""Trusted operator encrypted recovery rehearsal; never changes the live database."""
import sqlite3
import tempfile
from pathlib import Path
from contextlib import closing
from .aegis_encrypted_backup import encrypt,decrypt_restore
from .titan_backup import check
from .science import digest

def rehearse(database,backup_key,*,allow_backup=False):
    if allow_backup is not True:raise ValueError("Explicit backup authorization required")
    with tempfile.TemporaryDirectory(prefix="aegis-drill-") as tmp:
        envelope=Path(tmp)/"snapshot.enc";candidate=Path(tmp)/"restore.sqlite"
        saved=encrypt(database,envelope,backup_key)
        restored=decrypt_restore(envelope,candidate,backup_key)
        with closing(sqlite3.connect(candidate)) as db:
            check(db)
            sessions=db.execute("SELECT count(*) FROM sessions").fetchone()[0]
            limits=db.execute("SELECT count(*) FROM auth_limits").fetchone()[0]
            if sessions or limits:raise RuntimeError("Restored credentials not revoked")
        data={"snapshot_sha256":saved["sha256"],"restored_sha256":restored["sha256"],
              "encrypted_snapshot_authenticated":True,"sqlite_integrity_checked":True,"sessions_revoked":True,
              "rate_limits_reset":True,"active_database_switched":False,"temporary_plaintext_used":True,
              "vault_key_recovery_verified":False,"secure_erasure_guaranteed":False,"full_application_recovery_qualified":False}
    return data|{"report_sha256":digest(data)}
