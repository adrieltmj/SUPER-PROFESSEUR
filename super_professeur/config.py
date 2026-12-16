from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    database: str = "var/super-professeur.sqlite3"
    session_seconds: int = 86400
    max_request_bytes: int = 16384
    local_model: str | None = None
    local_model_fallback: str | None = None
    qualified_manifest: str | None = None
    qualified_manifest_sha256: str | None = None
    warm_cpu_cache: bool = False

    @classmethod
    def from_env(cls):
        warm = os.environ.get("SP_CPU_WARM_CACHE", "0")
        if warm not in ("0", "1"):
            raise ValueError("Invalid CPU cache flag")
        return cls(database=os.environ.get("SP_DATABASE", cls.database),
                   session_seconds=int(os.environ.get("SP_SESSION_SECONDS", "86400")),
                   local_model=os.environ.get("SP_LOCAL_MODEL") or None,
                   local_model_fallback=os.environ.get("SP_LOCAL_MODEL_FALLBACK") or None,
                   qualified_manifest=os.environ.get("SP_QUALIFIED_MANIFEST") or None,
                   qualified_manifest_sha256=os.environ.get("SP_QUALIFIED_MANIFEST_SHA256") or None,
                   warm_cpu_cache=warm == "1")

    def __post_init__(self):
        if bool(self.qualified_manifest) != bool(self.qualified_manifest_sha256):
            raise ValueError("Qualified manifest and digest must be paired")
        if self.qualified_manifest and (self.local_model or self.local_model_fallback):
            raise ValueError("Qualified mode cannot use experimental providers")
        if type(self.warm_cpu_cache) is not bool or (self.warm_cpu_cache and not self.qualified_manifest):
            raise ValueError("CPU cache requires explicit qualified mode")
        if not self.database or self.database == ":memory:":
            raise ValueError("A persistent SQLite file is required")
        if not 60 <= self.session_seconds <= 604800:
            raise ValueError("Invalid session lifetime")
        if not 1024 <= self.max_request_bytes <= 1048576:
            raise ValueError("Invalid request size")
