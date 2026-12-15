"""Optional server-key encrypted private notes; not whole-database encryption."""
import json
import re
import secrets
import time
from .science import canonical

def key_from_hex(value):
    if value is None:return None
    if not isinstance(value,str) or not re.fullmatch(r"[0-9a-fA-F]{64}",value):raise ValueError("Invalid vault key configuration")
    return bytes.fromhex(value)

class Vault:
    def __init__(self,store,key=None,clock=time.time):
        self.store,self.clock=store,clock
        self.cipher=None
        if key is not None:
            if not isinstance(key,bytes) or len(key)!=32:raise ValueError("Vault key must contain 32 random bytes")
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            self.cipher=AESGCM(key)
    def initialize(self):
        with self.store.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS aegis_vault (id TEXT PRIMARY KEY,owner INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,revision INTEGER NOT NULL,nonce BLOB NOT NULL,ciphertext BLOB NOT NULL,updated INTEGER NOT NULL)")
            db.execute("CREATE INDEX IF NOT EXISTS aegis_vault_owner ON aegis_vault(owner,updated)")
    def require(self):
        if self.cipher is None:raise ValueError("Encrypted vault is not configured")
    @staticmethod
    def aad(owner,ident,revision):
        return canonical(["aegis-vault-v1",owner,ident,revision]).encode()
    def encrypt(self,owner,ident,revision,title,text):
        self.require()
        if not isinstance(title,str) or not 1<=len(title.strip())<=100 or any(ord(c)<32 for c in title) or not isinstance(text,str) or not 1<=len(text.encode())<=8000 or "\x00" in text:
            raise ValueError("Invalid private note")
        nonce=secrets.token_bytes(12)
        payload={"title":title.strip(),"text":text}
        return nonce,self.cipher.encrypt(nonce,canonical(payload).encode(),self.aad(owner,ident,revision))
    def decode(self,row):
        self.require()
        from cryptography.exceptions import InvalidTag
        try:
            data=json.loads(self.cipher.decrypt(row["nonce"],row["ciphertext"],self.aad(row["owner"],row["id"],row["revision"])))
        except (InvalidTag,ValueError,UnicodeError,TypeError) as exc:raise RuntimeError("Encrypted note integrity failure") from exc
        if not isinstance(data,dict) or set(data)!={"title","text"}:raise RuntimeError("Encrypted note schema failure")
        return data|{"id":row["id"],"revision":row["revision"],"updated":row["updated"]}
    def _row(self,db,owner,ident):
        row=db.execute("SELECT * FROM aegis_vault WHERE owner=? AND id=?",(owner,ident)).fetchone()
        if row is None:raise LookupError("Note unavailable")
        return row
    def create(self,owner,title,text):
        ident=secrets.token_urlsafe(24);now=int(self.clock())
        nonce,encrypted=self.encrypt(owner,ident,1,title,text)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT count(*) FROM aegis_vault WHERE owner=?",(owner,)).fetchone()[0]>=100:raise ValueError("Vault capacity reached")
            db.execute("INSERT INTO aegis_vault VALUES(?,?,?,?,?,?)",(ident,owner,1,nonce,encrypted,now))
            return self.decode(self._row(db,owner,ident))
    def get(self,owner,ident):
        self.require()
        with self.store.connect() as db:return self.decode(self._row(db,owner,ident))
    def list(self,owner):
        self.require()
        with self.store.connect() as db:
            return {"notes":[dict(r) for r in db.execute("SELECT id,revision,updated FROM aegis_vault WHERE owner=? ORDER BY updated DESC,id",(owner,))]}
    def update(self,owner,ident,title,text,expected_revision):
        self.require()
        if type(expected_revision) is not int or expected_revision<1:raise ValueError("Invalid revision")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE");old=self._row(db,owner,ident);self.decode(old)
            if old["revision"]!=expected_revision:raise ValueError("Revision conflict")
            rev=expected_revision+1;nonce,encrypted=self.encrypt(owner,ident,rev,title,text)
            db.execute("UPDATE aegis_vault SET revision=?,nonce=?,ciphertext=?,updated=? WHERE owner=? AND id=?",(rev,nonce,encrypted,int(self.clock()),owner,ident))
            return self.decode(self._row(db,owner,ident))
    def delete(self,owner,ident,expected_revision):
        self.require()
        if type(expected_revision) is not int or expected_revision<1:raise ValueError("Invalid revision")
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE");row=self._row(db,owner,ident)
            if row["revision"]!=expected_revision:raise ValueError("Revision conflict")
            db.execute("DELETE FROM aegis_vault WHERE owner=? AND id=?",(owner,ident))
        return {"deleted":True,"secure_erasure_guaranteed":False}
