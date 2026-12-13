"""LOGOS-LINK v1: bounded, deterministic knowledge transport.
Packets are untrusted data, not commands, verified facts, or training permission.
"""
import hashlib
import json
import struct
import zlib

MAGIC = b"LL1\x00"
MAX_RAW = 1024 * 1024
MAX_RECORDS = 1024
MAX_WIRE = MAX_RAW + 4096
KINDS = frozenset("KRPECHQV")
FIELDS = frozenset(("k", "d", "t", "s", "l"))

def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")

def _record(record):
    if type(record) is not dict or set(record) != FIELDS:
        raise ValueError("Expected k,d,t,s,l fields")
    limits = {"k": 1, "d": 96, "t": 8192, "s": 1024, "l": 16}
    for field, limit in limits.items():
        v = record[field]
        if type(v) is not str or not v.strip() or len(v.encode("utf-8")) > limit:
            raise ValueError("Invalid record field: " + field)
    if record["k"] not in KINDS:
        raise ValueError("Unknown knowledge kind")
    return dict(record)

def record_id(record):
    return hashlib.sha256(_canonical(_record(record))).hexdigest()

def encode(records):
    if type(records) is not list or not 1 <= len(records) <= MAX_RECORDS:
        raise ValueError("Invalid batch size")
    unique = {}
    for record in records:
        r = _record(record)
        unique.setdefault(record_id(r), r)
    raw = _canonical(list(unique.values()))
    if len(raw) > MAX_RAW:
        raise ValueError("Batch too large")
    compressed = zlib.compress(raw, 6)
    packet = MAGIC + struct.pack(">I", len(raw)) + hashlib.sha256(raw).digest() + compressed
    if len(packet) > MAX_WIRE:
        raise ValueError("Packet too large")
    return packet

def decode(packet):
    if type(packet) is not bytes or not 41 <= len(packet) <= MAX_WIRE or packet[:4] != MAGIC:
        raise ValueError("Invalid LOGOS-LINK packet")
    size = struct.unpack(">I", packet[4:8])[0]
    if not 1 <= size <= MAX_RAW:
        raise ValueError("Invalid expanded length")
    decoder = zlib.decompressobj()
    try:
        raw = decoder.decompress(packet[40:], size + 1)
    except zlib.error as exc:
        raise ValueError("Invalid compressed data") from exc
    if len(raw) != size or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError("Invalid compressed length or trailing data")
    if hashlib.sha256(raw).digest() != packet[8:40]:
        raise ValueError("Integrity mismatch")
    try:
        records = json.loads(raw)
        if type(records) is not list or not 1 <= len(records) <= MAX_RECORDS:
            raise ValueError("Invalid record count")
        records = [_record(r) for r in records]
        if _canonical(records) != raw or len({record_id(r) for r in records}) != len(records):
            raise ValueError("Noncanonical or duplicate record")
    except (UnicodeError, RecursionError, TypeError) as exc:
        raise ValueError("Invalid knowledge payload") from exc
    return [{"id": record_id(r), "record": r, "status": "quarantined",
             "training_eligible": False} for r in records]
