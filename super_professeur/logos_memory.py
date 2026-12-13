"""Local LOGOS memory. Untrusted packets never become retrieval context automatically."""
import json
import re
import sqlite3
import unicodedata
from contextlib import closing
from .logos_link import decode, record_id
from .logos_teacher import pack_curriculum, verified_examples

MAX_ROWS = 20000
MAX_QUERY = 256

def _tokens(text):
    return set(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))

class Memory:
    def __init__(self, path):
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("Persistent file required")
        with closing(self._connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS knowledge(
                id TEXT PRIMARY KEY, record TEXT NOT NULL, domain TEXT NOT NULL,
                language TEXT NOT NULL, status TEXT NOT NULL
                CHECK(status IN ('quarantined','template_verified')),
                lesson TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("CREATE INDEX IF NOT EXISTS knowledge_lookup ON knowledge(status,domain,language)")
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    def ingest(self, packet):
        records = decode(packet)
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            count = db.execute("SELECT count(*) FROM knowledge").fetchone()[0]
            added = 0
            for item in records:
                r = item["record"]
                existing = db.execute("SELECT 1 FROM knowledge WHERE id=?", (item["id"],)).fetchone()
                if existing:
                    continue
                if count + added >= MAX_ROWS:
                    raise ValueError("Memory capacity exceeded")
                db.execute("INSERT INTO knowledge(id,record,domain,language,status) VALUES(?,?,?,?,?)",
                           (item["id"],json.dumps(r,ensure_ascii=False,sort_keys=True),r["d"],r["l"],"quarantined"))
                added += 1
        return {"added":added,"duplicates":len(records)-added}

    def admit_training_templates(self, packet):
        # Regenerate trusted examples; refuse arbitrary records and all evaluation sets.
        lessons = verified_examples(packet, "train")
        records = decode(packet)
        by_id = {r["id"]:r for r in lessons}
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            count = db.execute("SELECT count(*) FROM knowledge").fetchone()[0]
            added = 0
            for item in records:
                r = item["record"]
                lesson = by_id[item["id"]]
                if not lesson["training_eligible"]:
                    raise ValueError("Not a training template")
                current = db.execute("SELECT status FROM knowledge WHERE id=?", (item["id"],)).fetchone()
                if not current:
                    if count + added >= MAX_ROWS:
                        raise ValueError("Memory capacity exceeded")
                    added += 1
                db.execute("""INSERT INTO knowledge(id,record,domain,language,status,lesson)
                    VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status,lesson=excluded.lesson""",
                    (item["id"],json.dumps(r,ensure_ascii=False,sort_keys=True),r["d"],r["l"],
                     "template_verified",json.dumps(lesson,ensure_ascii=False,sort_keys=True)))
        return {"admitted":len(lessons),"new":added}

    def search(self, query, domain=None, language=None, limit=5):
        """Bounded lexical retrieval of validated training templates, not general facts."""
        if type(query) is not str or not 1<=len(query)<=MAX_QUERY or type(limit) is not int or not 1<=limit<=20:
            raise ValueError("Invalid search")
        terms = _tokens(query)
        if not terms:
            return []
        sql = "SELECT id,record,lesson FROM knowledge WHERE status='template_verified'"
        args = []
        for field,value in (("domain",domain),("language",language)):
            if value is not None:
                if type(value) is not str or not 1<=len(value)<=96:
                    raise ValueError("Invalid filter")
                sql += " AND "+field+"=?"
                args.append(value)
        matches=[]
        trusted={r['id']:r for r in verified_examples(pack_curriculum()['train'],'train')}
        with closing(self._connect()) as db:
            for row in db.execute(sql+" ORDER BY id LIMIT ?", (*args,MAX_ROWS)):
                r=json.loads(row["record"])
                if record_id(r)!=row["id"]:
                    raise ValueError("Stored record integrity mismatch")
                # Recheck the stored record against current deterministic verifier.
                # Never trust the cached lesson or SQL status alone.
                lesson=trusted.get(row['id'])
                if lesson is None or lesson!=json.loads(row["lesson"]):
                    raise ValueError("Stored lesson integrity mismatch")
                words=_tokens(lesson["prompt"]+" "+lesson["chosen"]+" "+lesson["topic"])
                score=len(terms & words)
                if score:
                    matches.append((score,row["id"],lesson))
        matches.sort(key=lambda x:(-x[0],x[1]))
        return [{"score":score,**lesson} for score,_,lesson in matches[:limit]]

    def stats(self):
        with closing(self._connect()) as db:
            counts=dict(db.execute("SELECT status,count(*) FROM knowledge GROUP BY status").fetchall())
        return {"quarantined":counts.get("quarantined",0),"template_verified":counts.get("template_verified",0)}
