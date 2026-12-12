from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    database: str = "var/super-professeur.sqlite3"
    session_seconds: int = 86400
    max_request_bytes: int = 16384

    @classmethod
    def from_env(cls):
        return cls(database=os.environ.get("SP_DATABASE", cls.database),
                   session_seconds=int(os.environ.get("SP_SESSION_SECONDS", "86400")))

    def __post_init__(self):
        if not self.database or self.database == ":memory:":
            raise ValueError("A persistent SQLite file is required")
        if not 60 <= self.session_seconds <= 604800:
            raise ValueError("Invalid session lifetime")
        if not 1024 <= self.max_request_bytes <= 1048576:
            raise ValueError("Invalid request size")
