"""T. INFINITY 196: bounded compression for fixed public UI assets only.

No compression of user data, credentials, dynamic API responses or backups.
The large workspace UI module is loaded on its first request.
"""
from functools import lru_cache
import gzip
from importlib import import_module
from math import isfinite
from fastapi.responses import Response

_ASSETS = {
    "atelier.html": ("logos_omega_teaching_ui", "HTML", "text/html"),
    "atelier.css": ("logos_omega_teaching_ui", "CSS", "text/css"),
    "atelier.js": ("logos_omega_teaching_ui", "JS", "application/javascript"),
    "workspace.html": ("professor_workspace_ui", "HTML", "text/html"),
    "workspace.css": ("professor_workspace_ui", "CSS", "text/css"),
    "workspace.js": ("professor_workspace_ui", "JS", "application/javascript"),
}

def encoding(header):
    if not header:
        return "identity"
    qualities = {}
    for item in header.split(","):
        fields = item.strip().lower().split(";")
        name = fields[0].strip()
        if name not in ("gzip", "identity", "*"):
            continue
        q = 1.0
        for part in fields[1:]:
            key, sep, value = part.strip().partition("=")
            if key.strip() == "q":
                try:
                    q = float(value) if sep else 0.0
                except ValueError:
                    q = 0.0
                if not isfinite(q) or not 0 <= q <= 1:
                    q = 0.0
        # Conservative treatment of duplicates.
        qualities[name] = min(q, qualities.get(name, 1.0))
    gz = qualities.get("gzip", qualities.get("*", 0.0))
    identity = qualities.get("identity", 0.0 if qualities.get("*") == 0 else 1.0)
    if gz > 0 and gz >= identity:
        return "gzip"
    if identity > 0:
        return "identity"
    return "gzip" if gz > 0 else None

@lru_cache(maxsize=6)
def _compressed(asset):
    raw, _ = _raw(asset)
    return gzip.compress(raw, compresslevel=6, mtime=0)

def _raw(asset):
    module, attr, mime = _ASSETS[asset]
    source = getattr(import_module("." + module, __package__), attr)
    return source.encode("utf-8"), mime

def static_response(asset, header, security_headers):
    mode = encoding(header)
    headers = dict(security_headers)
    headers["Vary"] = "Accept-Encoding"
    headers["Cache-Control"] = "no-store"
    if mode is None:
        return Response(status_code=406, headers=headers)
    if mode == "gzip":
        body = _compressed(asset)
        mime = _ASSETS[asset][2]
        headers["Content-Encoding"] = "gzip"
    else:
        body, mime = _raw(asset)
    return Response(body, media_type=mime, headers=headers)

def asset_sizes():
    """Uncompressed and gzip transport sizes; not installer or process RSS."""
    return {asset: {"raw_bytes": len(_raw(asset)[0]),
                    "gzip_bytes": len(_compressed(asset))}
            for asset in _ASSETS}
