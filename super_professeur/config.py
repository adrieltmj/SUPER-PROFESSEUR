from dataclasses import dataclass,field
import os

@dataclass(frozen=True)
class Settings:
    database: str = "var/super-professeur.sqlite3"
    session_seconds: int = 86400
    max_request_bytes: int = 16384
    local_model: str | None = None
    local_model_fallback: str | None = None
    vault_key_hex: str | None = field(default=None,repr=False)

    @classmethod
    def from_env(cls):
        return cls(database=os.environ.get("SP_DATABASE", cls.database),
                   session_seconds=int(os.environ.get("SP_SESSION_SECONDS", "86400")),
                   max_request_bytes=int(os.environ.get("SP_MAX_REQUEST_BYTES", "16384")),
                   local_model=os.environ.get("SP_LOCAL_MODEL") or None,
                   local_model_fallback=os.environ.get("SP_LOCAL_MODEL_FALLBACK") or None,
                   vault_key_hex=os.environ.get("SP_VAULT_KEY_HEX") or None)

    def __post_init__(self):
        if not self.database or self.database == ":memory:":
            raise ValueError("A persistent SQLite file is required")
        if not 60 <= self.session_seconds <= 604800:
            raise ValueError("Invalid session lifetime")
        if not 1024 <= self.max_request_bytes <= 1048576:
            raise ValueError("Invalid request size")
