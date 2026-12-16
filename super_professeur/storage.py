"""Versioned SQLite storage; each operation owns its connection."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires_at);
CREATE TABLE IF NOT EXISTS attempts (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  lesson_id TEXT NOT NULL, correct INTEGER NOT NULL CHECK(correct IN (0,1)),
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS attempts_user ON attempts(user_id, lesson_id);
CREATE TABLE IF NOT EXISTS auth_limits (
  bucket TEXT PRIMARY KEY, count INTEGER NOT NULL, reset_at INTEGER NOT NULL
);
"""

REQUIRED_TABLES = {"users", "sessions", "attempts", "auth_limits"}

def schema_ready(db):
    names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    return db.execute("PRAGMA user_version").fetchone()[0] == 1 and REQUIRED_TABLES <= names

class Store:
    def __init__(self, path: str):
        self.path = path

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA busy_timeout = 5000")
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > 1:
                raise RuntimeError("Database schema is newer than application")
            if version == 0:
                db.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "\nPRAGMA user_version=1;\nCOMMIT;")

            if not schema_ready(db):
                raise RuntimeError("Incomplete database schema")

    def ready(self):
        with self.connect() as db:
            return schema_ready(db)

    def add_attempt(self, user_id, lesson_id, correct, now):
        with self.connect() as db:
            db.execute("INSERT INTO attempts(user_id,lesson_id,correct,created_at) VALUES(?,?,?,?)",
                       (user_id, lesson_id, int(correct), now))

    def progress(self, user_id):
        with self.connect() as db:
            rows = db.execute("SELECT lesson_id, COUNT(*) AS attempts, SUM(correct) AS correct FROM attempts WHERE user_id=? GROUP BY lesson_id ORDER BY lesson_id", (user_id,)).fetchall()
            return [dict(row) for row in rows]
