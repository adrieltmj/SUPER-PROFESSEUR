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
