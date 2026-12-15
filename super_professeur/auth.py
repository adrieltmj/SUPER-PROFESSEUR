"""Opaque expiring sessions and password hashing; no credentials in logs."""
import hashlib
import hmac
import re
import secrets
import sqlite3
import time

USERNAME = re.compile(r"[a-z0-9][a-z0-9_.-]{2,31}\Z")
N, R, P = 2**14, 8, 1

class AuthError(Exception):
    pass

class RateLimited(AuthError):
    pass

def password_hash(password, salt=None):
    salt = secrets.token_bytes(16) if salt is None else salt
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=N, r=R, p=P, dklen=32)
    return salt.hex() + ":" + digest.hex()

def verify_password(password, encoded):
    salt, _ = encoded.split(":", 1)
    return hmac.compare_digest(password_hash(password, bytes.fromhex(salt)), encoded)

def token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

class Auth:
    def __init__(self, store, lifetime, clock=time.time):
        self.store, self.lifetime, self.clock = store, lifetime, clock
        self.dummy = password_hash(secrets.token_urlsafe(32))

    def limit(self, bucket, maximum=8, window=300):
        now = int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM auth_limits WHERE reset_at<=?", (now,))
            row = db.execute("SELECT count FROM auth_limits WHERE bucket=?", (bucket,)).fetchone()
            if row and row["count"] >= maximum:
                raise RateLimited("Too many attempts")
            db.execute("INSERT INTO auth_limits(bucket,count,reset_at) VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET count=count+1", (bucket, now+window))

    def register(self, username, password):
        if not USERNAME.fullmatch(username) or not 12 <= len(password) <= 128:
            raise AuthError("Invalid credentials format")
        encoded = password_hash(password)
        try:
            with self.store.connect() as db:
                db.execute("INSERT INTO users(username,password_hash,created_at) VALUES(?,?,?)", (username, encoded, int(self.clock())))
        except sqlite3.IntegrityError as exc:
            raise AuthError("Unable to register") from exc

    def login(self, username, password):
        with self.store.connect() as db:
            row = db.execute("SELECT id,password_hash FROM users WHERE username=?", (username,)).fetchone()
        valid = verify_password(password, row["password_hash"] if row else self.dummy)
        if not row or not valid:
            raise AuthError("Invalid credentials")
        token = secrets.token_urlsafe(32)
        now = int(self.clock())
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current=db.execute("SELECT password_hash FROM users WHERE id=?",(row["id"],)).fetchone()
            if current is None or current["password_hash"]!=row["password_hash"]:raise AuthError("Invalid credentials")
            db.execute("DELETE FROM sessions WHERE expires_at<=?", (now,))
            db.execute("INSERT INTO sessions(token_hash,user_id,expires_at) VALUES(?,?,?)", (token_hash(token), row["id"], now+self.lifetime))
        return token

    def resolve(self, token):
        if not token or len(token) > 128:
            raise AuthError("Invalid session")
        with self.store.connect() as db:
            row = db.execute("SELECT users.id,username FROM sessions JOIN users ON users.id=sessions.user_id WHERE token_hash=? AND expires_at>?", (token_hash(token), int(self.clock()))).fetchone()
        if not row:
            raise AuthError("Invalid session")
        return dict(row)

    def revoke(self, token):
        with self.store.connect() as db:
            db.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash(token),))

    def _active(self,db,owner,token):
        if not isinstance(token,str) or not token or len(token)>128:raise AuthError("Invalid session")
        if db.execute("SELECT 1 FROM sessions WHERE user_id=? AND token_hash=? AND expires_at>?",(owner,token_hash(token),int(self.clock()))).fetchone() is None:
            raise AuthError("Invalid session")

    def change_password(self,owner,token,current_password,new_password):
        if not isinstance(current_password,str) or not isinstance(new_password,str) or not 12<=len(new_password)<=128 or not 12<=len(current_password)<=128 or new_password==current_password:
            raise AuthError("Invalid password change")
        with self.store.connect() as db:
            self._active(db,owner,token)
            old=db.execute("SELECT password_hash FROM users WHERE id=?",(owner,)).fetchone()
        if old is None or not verify_password(current_password,old["password_hash"]):raise AuthError("Invalid credentials")
        new=password_hash(new_password)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE");self._active(db,owner,token)
            if db.execute("UPDATE users SET password_hash=? WHERE id=? AND password_hash=?",(new,owner,old["password_hash"])).rowcount!=1:
                raise AuthError("Password changed concurrently")
            count=db.execute("DELETE FROM sessions WHERE user_id=?",(owner,)).rowcount
        return {"password_changed":True,"sessions_revoked":count,"login_required":True}

    def revoke_all(self,owner,token):
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE");self._active(db,owner,token)
            count=db.execute("DELETE FROM sessions WHERE user_id=?",(owner,)).rowcount
        return {"sessions_revoked":count,"login_required":True}
