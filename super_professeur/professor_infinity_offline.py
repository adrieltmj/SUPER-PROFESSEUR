"""T. INFINITY 194: versioned, portable offline workspace snapshots.

Pure local serialization. No filesystem access, network, credentials, model
weights or executable code. SHA-256 checks accidental corruption, not authorship.
"""
import hashlib
import hmac
import json

from .professor_workspace_documents import normalize
from .professor_workspace_research import review

MAX_BYTES = 600_000
VERSION = 1

def canonical(value):
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        raise ValueError("Invalid snapshot data") from exc

def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result

def _normalize(data):
    if type(data) is not dict or not data or not set(data) <= {"document", "research"}:
        raise ValueError("Unsupported snapshot sections")
    output = {}
    if "document" in data:
        output["document"] = normalize(data["document"])
    if "research" in data:
        output["research"] = review(data["research"])["draft"]
    return output

def export_snapshot(data):
    payload = {"version": VERSION, "format": "sp-workspace", "data": _normalize(data)}
    raw = canonical(payload)
    envelope = {**payload, "sha256": hashlib.sha256(raw).hexdigest()}
    encoded = canonical(envelope)
    if len(encoded) > MAX_BYTES:
        raise ValueError("Snapshot size limit")
    return encoded.decode("utf-8")

def restore_snapshot(text):
    if type(text) is not str or len(text) > MAX_BYTES:
        raise ValueError("Invalid snapshot size")
    try:
        raw = text.encode("utf-8")
        if len(raw) > MAX_BYTES:
            raise ValueError("Snapshot size limit")
        envelope = json.loads(raw, object_pairs_hook=_unique)
    except (UnicodeError, RecursionError, ValueError) as exc:
        raise ValueError("Invalid snapshot encoding") from exc
    if type(envelope) is not dict or set(envelope) != {"version", "format", "data", "sha256"}:
        raise ValueError("Invalid snapshot envelope")
    if type(envelope["version"]) is not int or envelope["version"] != VERSION or envelope["format"] != "sp-workspace":
        raise ValueError("Unsupported snapshot version")
    digest = envelope["sha256"]
    if type(digest) is not str or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ValueError("Invalid snapshot checksum")
    payload = {k: envelope[k] for k in ("version", "format", "data")}
    if not hmac.compare_digest(hashlib.sha256(canonical(payload)).hexdigest(), digest):
        raise ValueError("Snapshot integrity mismatch")
    normalized = _normalize(envelope["data"])
    if canonical(normalized) != canonical(envelope["data"]):
        raise ValueError("Snapshot data is not canonical")
    return {"data": normalized, "sha256": digest, "version": VERSION,
            "authenticated": False, "training_authorized": False, "stored": False}
