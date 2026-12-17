"""Local-only restoration and checkpoint identity. No remote code or training."""
import hashlib
import json
import math
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
from types import SimpleNamespace

from . import logos_archive as archive


def digest(obj):
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                     allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def read_json(path, limit=4_000_000):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError("missing or oversized JSON")
    data = json.loads(path.read_bytes(), object_pairs_hook=archive.unique_object)
    if not isinstance(data, dict):
        raise ValueError("JSON object required")
    return data


def hash_file(path):
    with path.open("rb") as stream:
        return archive.sha256(stream)


def restore_v3(source, private_parent):
    """Restore the pinned backup only, to a new private directory. No deserialization."""
    inventory = archive.inspect_archive(source)
    parent = Path(private_parent).resolve(strict=True)
    root = Path(tempfile.mkdtemp(prefix="logos-v3-", dir=parent))
    try:
        with zipfile.ZipFile(source) as z:
            for item in inventory["files"]:
                info = z.getinfo(item["path"])
                archive.safe_member(info)
                if info.file_size != item["bytes"]:
                    raise ValueError("archive changed")
                output = root / item["path"]
                output.parent.mkdir(exist_ok=True, parents=True)
                with z.open(info) as src, output.open("xb") as dst:
                    shutil.copyfileobj(src, dst, length=1024 * 1024)
                if output.stat().st_size != item["bytes"] or hash_file(output) != item["sha256"]:
                    raise ValueError("restored file mismatch")
        if hash_file(Path(source)) != inventory["archive_sha256"]:
            raise ValueError("archive changed during restoration")
        return dict(inventory, restored_at=str(root), restored_files_verified=True)
    except BaseException:
        shutil.rmtree(root)
        raise


def _regular(root, name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,180}", name):
        raise ValueError("invalid checkpoint filename")
    p = root / name
    if p.is_symlink() or not p.is_file():
        raise ValueError("expected regular local file")
    return p


def _tensor_info(path):
    # Reuse the same size, dtype and span checks as the archive reader.
    info = SimpleNamespace(file_size=path.stat().st_size)
    reader = SimpleNamespace(open=lambda _: path.open("rb"))
    checked = archive.safetensor_header(reader, info)
    with path.open("rb") as f:
        size = int.from_bytes(f.read(8), "little")
        if not 2 <= size <= archive.MAX_HEADER:
            raise ValueError("invalid header")
        header = json.loads(f.read(size), object_pairs_hook=archive.unique_object)
    header.pop("__metadata__", None)
    if len(header) != checked["tensor_count"]:
        raise ValueError("changed tensor header")
    for name, item in header.items():
        if not name or item["dtype"] not in {"BF16", "F16", "F32"} or not math.prod(item["shape"]):
            raise ValueError("expected unquantized dense weights")
    return header


def inventory(directory):
    """Fingerprint a dedicated, flat, dense model directory, never an adapter."""
    root = Path(directory).resolve(strict=True)
    names = {p.name for p in root.iterdir()}
    required = {"tokenizer.json", "tokenizer_config.json", "config.json"}
    if not required <= names or len(names) > 300:
        raise ValueError("missing configuration/tokenizer or too many files")
    if any(n.startswith("adapter") or n.endswith((".py", ".pt", ".pth", ".bin", ".pkl"))
           for n in names):
        raise ValueError("dedicated safetensors base directory required")
    files = {name: _regular(root, name) for name in sorted(names)}
    cfg = read_json(files["config.json"])
    tok = read_json(files["tokenizer_config.json"])
    if (cfg.get("model_type") not in {"qwen2", "qwen3", "llama"} or
            any(k in cfg for k in ("auto_map", "quantization_config", "num_local_experts"))
            or "auto_map" in tok):
        raise ValueError("unsupported architecture or custom code")
    for key in ("hidden_size", "num_hidden_layers", "vocab_size", "max_position_embeddings",
                "num_attention_heads", "intermediate_size"):
        if type(cfg.get(key)) is not int or cfg[key] < 1:
            raise ValueError("invalid model dimensions")
    if (cfg["num_hidden_layers"] > 256 or cfg["hidden_size"] > 32768 or
            cfg["vocab_size"] > 2_000_000 or cfg["num_attention_heads"] > 512 or
            cfg["intermediate_size"] > 262144):
        raise ValueError("unsupported model dimensions")
    shards = {n for n in names if n.endswith(".safetensors")}
    index = "model.safetensors.index.json"
    if index in names:
        mapping = read_json(files[index]).get("weight_map")
        if (not isinstance(mapping, dict) or not mapping or
                not all(isinstance(n, str) for n in mapping.values()) or
                set(mapping.values()) != shards or "model.safetensors" in shards):
            raise ValueError("inconsistent shard index")
    elif shards == {"model.safetensors"}:
        mapping = None
    else:
        raise ValueError("missing safetensors checkpoint or shard index")
    locations, shapes, dtypes = {}, {}, set()
    for name in sorted(shards):
        for key, entry in _tensor_info(files[name]).items():
            if key in locations:
                raise ValueError("duplicate tensor across shards")
            locations[key] = name
            shapes[key] = entry["shape"]
            dtypes.add(entry["dtype"])
    if mapping is not None and locations != mapping:
        raise ValueError("tensor and shard locations disagree")
    embedding = [cfg["vocab_size"], cfg["hidden_size"]]
    if shapes.get("model.embed_tokens.weight") != embedding:
        raise ValueError("invalid input embedding")
    if not cfg.get("tie_word_embeddings") and shapes.get("lm_head.weight") != embedding:
        raise ValueError("missing or incompatible output head")
    for i in range(cfg["num_hidden_layers"]):
        if f"model.layers.{i}.self_attn.q_proj.weight" not in shapes:
            raise ValueError("missing attention layer")
    elements = sum(math.prod(shape) for shape in shapes.values())
    return {"files": {n: hash_file(p) for n, p in files.items()},
            "architecture": cfg["model_type"], "context": cfg["max_position_embeddings"],
            "vocab_size": cfg["vocab_size"], "layers": cfg["num_hidden_layers"],
            "tensors": len(shapes), "shards": len(shards), "dtypes": sorted(dtypes),
            "stored_elements": elements, "shape_sha256": digest(shapes),
            "weight_bytes": sum(files[n].stat().st_size for n in shards),
            "checkpoint_integrity_verified": False, "model_loaded": False,
            "training_authorized": False, "qualification_pass": False}


def verify(directory, reference, *, target_14b=True):
    """Reference must come from a separate trusted record, not this scan."""
    for key in ("origin", "revision", "rights_reference"):
        if not isinstance(reference.get(key), str) or not reference[key].strip():
            raise ValueError("source, revision and rights evidence required")
    expected = reference.get("parameters")
    if type(expected) is not int or expected < 1:
        raise ValueError("invalid expected count")
    if target_14b and not 13_500_000_000 <= expected < 15_000_000_000:
        raise ValueError("not in the proposed LOGOS 14B size band")
    observed = inventory(directory)
    if reference.get("files") != observed["files"] or expected != observed["stored_elements"]:
        raise ValueError("reference hashes or stored parameter count differ")
    return dict(observed, checkpoint_integrity_verified=True,
                reference_sha256=digest(reference), rights_independently_verified=False,
                identity_scope="matches supplied reference, pending runtime checks")


def resources(parameters, *, tokens=None, tokens_per_second=None, hourly_price=None):
    if type(parameters) is not int or not 0 < parameters <= 10**12:
        raise ValueError("invalid parameters")
    result = {"parameters": parameters, "weight_only_bytes": {
        str(bits): (parameters * bits + 7) // 8 for bits in (4, 8, 16, 32)},
        "excludes": ["KV cache", "activations", "workspace", "quantization metadata", "optimizer"],
        "training_authorized": False, "cloud_authorized": False}
    if any(x is not None for x in (tokens, tokens_per_second, hourly_price)):
        if type(tokens) is not int or not 0 < tokens <= 10**16 or any(
                type(v) not in (int, float) or not math.isfinite(v) or not 0 < v <= 10**12
                for v in (tokens_per_second, hourly_price)):
            raise ValueError("supply measured throughput, token budget and hourly rate")
        hours = tokens / tokens_per_second / 3600
        result.update(estimated_hours=hours, estimated_compute_cost=hours * hourly_price)
    return result
