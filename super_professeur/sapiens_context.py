"""Private bounded conversational context. No stored model prompts or secrets by default."""
import json
import secrets
import time
from .sapiens_context_results import RESULT_SCHEMA

class ContextError(ValueError):
    pass

class Context:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock

    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS sapiens_context(id TEXT PRIMARY KEY,user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,topic TEXT NOT NULL,domain TEXT,created_at INTEGER NOT NULL,updated_at INTEGER NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS sapiens_context_owner ON sapiens_context(user_id,updated_at)")
            db.execute(RESULT_SCHEMA)

    def create(self,user_id,topic,domain=None):
        self.validate(topic,domain)
        now=int(self.clock());ident=secrets.token_urlsafe(24)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM sapiens_context WHERE user_id=?",(user_id,)).fetchone()[0]>=100:
                raise ContextError("Context capacity reached")
            db.execute("INSERT INTO sapiens_context VALUES(?,?,?,?,?,?)",(ident,user_id,topic,domain,now,now))
        return self.get(user_id,ident)

    @staticmethod
    def validate(topic,domain):
        if not isinstance(topic,str) or not topic.strip() or len(topic)>300 or (domain is not None and (not isinstance(domain,str) or len(domain)>80)):
            raise ContextError("Invalid context")

    def get(self,user_id,ident):
        with self.store.connect() as db:
            row=db.execute("SELECT id,topic,domain,created_at,updated_at FROM sapiens_context WHERE id=? AND user_id=?",(ident,user_id)).fetchone()
        if row is None: raise LookupError("Context unavailable")
        return dict(row)

    def update(self,user_id,ident,topic,domain=None):
        self.validate(topic,domain)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old=db.execute("SELECT topic,domain FROM sapiens_context WHERE id=? AND user_id=?",(ident,user_id)).fetchone()
            if old is None: raise LookupError("Context unavailable")
            db.execute("UPDATE sapiens_context SET topic=?,domain=?,updated_at=? WHERE id=? AND user_id=?",(topic,domain,int(self.clock()),ident,user_id))
            if (old["topic"],old["domain"]) != (topic,domain):
                # Empty value is a tombstone, preserving the revision against stale writes.
                db.execute("INSERT INTO sapiens_result VALUES(?,?,1) ON CONFLICT(context_id) DO UPDATE SET value=excluded.value, revision=sapiens_result.revision+1",(ident,""))
        return self.get(user_id,ident)

    def delete(self,user_id,ident):
        with self.store.connect() as db:
            r=db.execute("DELETE FROM sapiens_context WHERE id=? AND user_id=?",(ident,user_id))
            if r.rowcount!=1: raise LookupError("Context unavailable")
