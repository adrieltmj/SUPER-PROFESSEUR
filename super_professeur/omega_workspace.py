"""Private versioned project documents and bounded exact scientific spreadsheet."""
import json
import re
import secrets
import time
from fractions import Fraction as F
from .math_tools import rational
from .science import canonical,digest

KINDS=("note","code","formula","table")
CELL=r"[A-H](?:[1-9]|1[0-9]|20)"
RANGE=re.compile(rf"=(SUM|MEAN|MIN|MAX)\(({CELL}):({CELL})\)\Z")
BINARY=re.compile(rf"=({CELL})([+\-*/])({CELL})\Z")
REFERENCE=re.compile(rf"=({CELL})\Z")

def spreadsheet(grid):
    if not isinstance(grid,list) or not 1<=len(grid)<=20 or not isinstance(grid[0],list) or not 1<=len(grid[0])<=8:
        raise ValueError("Expected 1–20 rows and 1–8 columns")
    width=len(grid[0]);height=len(grid)
    if any(not isinstance(row,list) or len(row)!=width or any(not isinstance(x,str) or not 1<=len(x)<=64 for x in row) for row in grid):
        raise ValueError("Rectangular nonempty string cells required")
    memo={};visiting=set()
    def coord(ref):
        row=int(ref[1:])-1;col=ord(ref[0])-65
        if row>=height or col>=width:raise ValueError("Cell reference outside table")
        return row,col
    def calc(row,col):
        key=(row,col)
        if key in memo:return memo[key]
        if key in visiting:raise ValueError("Circular cell reference")
        visiting.add(key)
        text=grid[row][col]
        try:
            if not text.startswith("="):value=rational(text)
            elif m:=REFERENCE.fullmatch(text):value=calc(*coord(m[1]))
            elif m:=BINARY.fullmatch(text):
                x,y=calc(*coord(m[1])),calc(*coord(m[3]))
                if m[2]=="+":value=x+y
                elif m[2]=="-":value=x-y
                elif m[2]=="*":value=x*y
                else:
                    if not y:raise ValueError("Division by zero")
                    value=x/y
            elif m:=RANGE.fullmatch(text):
                r,c=coord(m[2]);rr,cc=coord(m[3])
                if r>rr or c>cc:raise ValueError("Range must be ordered")
                values=[calc(i,j) for i in range(r,rr+1) for j in range(c,cc+1)]
                value=sum(values,F(0)) if m[1]=="SUM" else sum(values,F(0))/len(values) if m[1]=="MEAN" else min(values) if m[1]=="MIN" else max(values)
            else:raise ValueError("Unsupported formula")
            if value.numerator.bit_length()>1024 or value.denominator.bit_length()>1024:raise ValueError("Arithmetic budget exceeded")
            memo[key]=value;return value
        finally:visiting.remove(key)
    values=[[str(calc(i,j)) for j in range(width)] for i in range(height)]
    data={"rows":height,"columns":width,"values":values,"input_sha256":digest(grid),
          "exact_rational_arithmetic":True,"arbitrary_code_executed":False,"units_inferred":False}
    return data|{"report_sha256":digest(data)}

def document(title,kind,content):
    if not isinstance(title,str) or not 1<=len(title.strip())<=100 or any(ord(c)<32 for c in title) or kind not in KINDS:
        raise ValueError("Invalid document title or kind")
    if not isinstance(content,str) or len(content.encode("utf-8"))>8000 or "\0" in content:raise ValueError("Document exceeds text budget")
    if kind=="table":
        try:grid=json.loads(content)
        except (ValueError,RecursionError) as exc:raise ValueError("Table must contain a JSON matrix") from exc
        spreadsheet(grid)
    return {"title":title.strip(),"kind":kind,"content":content}

class Workspace:
    def __init__(self,store,clock=time.time):
        self.store,self.clock=store,clock
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS omega_projects (id TEXT PRIMARY KEY,owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,payload TEXT NOT NULL,checksum TEXT NOT NULL,updated INTEGER NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS omega_projects_owner ON omega_projects(owner,updated)")
    def _decode(self,row):
        p=json.loads(row["payload"])
        if digest(p)!=row["checksum"] or p["id"]!=row["id"]:raise RuntimeError("Project integrity mismatch")
        return p|{"sha256":row["checksum"],"updated":row["updated"]}
    def _read(self,db,owner,ident):
        row=db.execute("SELECT * FROM omega_projects WHERE owner=? AND id=?",(owner,ident)).fetchone()
        if row is None:raise LookupError("Project unavailable")
        return self._decode(row)
    def create(self,owner,title,kind,content):
        value=document(title,kind,content);ident=secrets.token_urlsafe(24);now=int(self.clock())
        p=value|{"id":ident,"revision":1,"previous_sha256":None}
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM omega_projects WHERE owner=?",(owner,)).fetchone()[0]>=100:raise ValueError("Project capacity reached")
            db.execute("INSERT INTO omega_projects VALUES(?,?,?,?,?)",(ident,owner,canonical(p),digest(p),now))
        return p|{"sha256":digest(p),"updated":now}
    def get(self,owner,ident):
        with self.store.connect() as db:return self._read(db,owner,ident)
    def list(self,owner):
        with self.store.connect() as db:
            rows=[self._decode(r) for r in db.execute("SELECT * FROM omega_projects WHERE owner=? ORDER BY updated DESC,id",(owner,))]
        return {"projects":[{k:v for k,v in r.items() if k!="content"} for r in rows]}
    def update(self,owner,ident,title,kind,content,expected_sha256):
        value=document(title,kind,content);now=int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE");old=self._read(db,owner,ident)
            if old["sha256"]!=expected_sha256:raise ValueError("Version conflict; reload before saving")
            p=value|{"id":ident,"revision":old["revision"]+1,"previous_sha256":old["sha256"]}
            db.execute("UPDATE omega_projects SET payload=?,checksum=?,updated=? WHERE id=? AND owner=?",(canonical(p),digest(p),now,ident,owner))
        return p|{"sha256":digest(p),"updated":now}
    def delete(self,owner,ident,expected_sha256):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE");old=self._read(db,owner,ident)
            if old["sha256"]!=expected_sha256:raise ValueError("Version conflict; reload before deleting")
            db.execute("DELETE FROM omega_projects WHERE owner=? AND id=?",(owner,ident))
        return {"deleted":True}
