"""Private numeric follow-up state with optimistic concurrency, no arbitrary prompts saved."""
from .math_tools import rational

RESULT_SCHEMA = "CREATE TABLE IF NOT EXISTS sapiens_result(context_id TEXT PRIMARY KEY REFERENCES sapiens_context(id) ON DELETE CASCADE, value TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>=1))"

class ContextConflict(ValueError):
    pass

class ContextResults:
    def __init__(self,store):self.store=store

    def initialize(self):
        with self.store.connect() as db:
            db.execute(RESULT_SCHEMA)

    def read(self,user_id,ident):
        with self.store.connect() as db:
            row=db.execute("SELECT r.value,r.revision FROM sapiens_context c LEFT JOIN sapiens_result r ON c.id=r.context_id WHERE c.id=? AND c.user_id=?",(ident,user_id)).fetchone()
        if row is None:raise LookupError("Context unavailable")
        return (None if row["value"] == "" else row["value"],row["revision"] or 0)

    def write(self,user_id,ident,value,expected_revision):
        if type(expected_revision) is not int or expected_revision < 0:
            raise ContextConflict("Invalid expected revision")
        canonical=str(rational(value))
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT r.revision FROM sapiens_context c LEFT JOIN sapiens_result r ON c.id=r.context_id WHERE c.id=? AND c.user_id=?",(ident,user_id)).fetchone()
            if row is None:raise LookupError("Context unavailable")
            rev=row["revision"] or 0
            if rev!=expected_revision:raise ContextConflict("Context changed; retry the question")
            db.execute("INSERT INTO sapiens_result VALUES(?,?,?) ON CONFLICT(context_id) DO UPDATE SET value=excluded.value, revision=excluded.revision",(ident,canonical,rev+1))
        return rev+1
