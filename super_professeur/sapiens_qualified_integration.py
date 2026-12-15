"""CH10: opt-in, offline qualification and reversible adapter integration.

Trusted manifest digest must come from an operator outside the candidate bundle.
No public API activation, download, training, or automatic promotion.
"""
import asyncio
import hashlib
import json
import re
from pathlib import Path
from .contracts import ModelRequest, ModelResponse
from .providers import ProviderError
from .sapiens_independent_eval import compare, digest, numeric
from .sapiens_training import MODEL, REVISION, RANK, ALPHA, attach

MAX_ADAPTER_BYTES = 32 * 1024 * 1024
REVIEW_AREAS = {"scientific_correctness", "pedagogy", "uncertainty",
                "safety", "reproducibility", "semantic_overlap", "provenance"}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def checked_adapter(path, expected):
    path = Path(path)
    if path.suffix != ".safetensors" or not path.is_file():
        raise ValueError("Expected local safetensors file")
    with path.open("rb") as f:
        data = f.read(MAX_ADAPTER_BYTES + 1)
    if not 8 <= len(data) <= MAX_ADAPTER_BYTES or sha256(data) != expected:
        raise ValueError("Adapter size or SHA-256 mismatch")
    return data


def qualify(manifest, trusted_digest, evidence, adapter_path):
    """Recompute the numeric gate and require externally pinned review metadata.

    The pin represents an explicit operator trust decision, not authentication
    of the reviewer or proof of the underlying claims by this module.
    """
    if not isinstance(trusted_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", trusted_digest):
        raise ValueError("Independent trusted manifest pin required")
    if not isinstance(manifest, dict) or digest(manifest) != trusted_digest:
        raise ValueError("Manifest integrity mismatch")
    expected_keys = {"model", "revision", "rank", "alpha", "adapter_sha256",
                     "evidence_sha256", "review", "candidate_report_sha256"}
    if set(manifest) != expected_keys:
        raise ValueError("Unexpected manifest schema")
    if (manifest["model"], manifest["revision"], manifest["rank"], manifest["alpha"]) != (
            MODEL, REVISION, RANK, ALPHA):
        raise ValueError("Unsupported pilot architecture or checkpoint")
    if set(evidence) != {"cases", "references", "manifest", "baseline", "candidate"}:
        raise ValueError("Unexpected evidence schema")
    if digest(evidence) != manifest["evidence_sha256"]:
        raise ValueError("Evaluation evidence mismatch")
    if digest(evidence["candidate"]) != manifest["candidate_report_sha256"]:
        raise ValueError("Candidate report mismatch")
    review = manifest["review"]
    if (not isinstance(review, dict) or set(review) != {"reviewer", "approved", "areas"}
            or not isinstance(review["reviewer"], str) or not review["reviewer"].strip()
            or review["approved"] is not True or not isinstance(review["areas"], dict)
            or set(review["areas"]) != REVIEW_AREAS
            or any(v is not True for v in review["areas"].values())):
        raise ValueError("Independent review incomplete")
    result = compare(evidence["cases"], evidence["references"], evidence["manifest"],
                     evidence["baseline"], evidence["candidate"])
    if result["numeric_pilot_passed"] is not True:
        raise ValueError("Numeric evaluation gate failed")
    return checked_adapter(adapter_path, manifest["adapter_sha256"])


def load_offline_adapter(data):
    """Load verified bytes onto a fresh local CPU checkpoint; never mutate baseline."""
    if not isinstance(data, bytes) or not 8 <= len(data) <= MAX_ADAPTER_BYTES:
        raise ValueError("Invalid adapter bytes")
    header_size = int.from_bytes(data[:8], "little")
    if not 2 <= header_size <= min(65536, len(data) - 8):
        raise ValueError("Invalid safetensors header")
    header = json.loads(data[8:8 + header_size])
    if not isinstance(header, dict) or header.get("__metadata__") != {
            "model": MODEL, "revision": REVISION, "rank": str(RANK), "alpha": str(ALPHA)}:
        raise ValueError("Adapter metadata mismatch")
    from safetensors.torch import load
    from .sapiens_cpu import CPUModel
    cpu = CPUModel(MODEL, REVISION, allow_download=False)
    params = attach(cpu.model, cpu.torch)
    loaded = load(data)
    if set(loaded) != set(params):
        raise ValueError("Adapter tensor keys mismatch")
    for name, param in params.items():
        tensor = loaded[name]
        if (tensor.shape != param.shape or tensor.dtype != param.dtype
                or not cpu.torch.isfinite(tensor).all().item()):
            raise ValueError("Adapter tensor shape, dtype or finite check failed")
    with cpu.torch.no_grad():
        for name, param in params.items():
            param.copy_(loaded[name])
            param.requires_grad_(False)
    cpu.model.eval()
    return TaggedProvider(cpu, sha256(data))


class TaggedProvider:
    def __init__(self, cpu, adapter_digest):
        self.cpu, self.adapter_digest = cpu, adapter_digest

    async def generate(self, request):
        result = await self.cpu.generate(request)
        return ModelResponse(result.text, result.provider + "+adapter:" + self.adapter_digest)


class QualifiedRouter:
    """In-memory pilot routing. Restart starts on baseline; no public API wiring."""
    def __init__(self, baseline):
        if baseline is None or not callable(getattr(baseline, "generate", None)):
            raise ValueError("Rollback provider required")
        self._baseline = baseline
        self._candidate = None
        self._lock = asyncio.Lock()

    @property
    def active(self):
        return "candidate" if self._candidate is not None else "baseline"

    async def activate(self, manifest, trusted_digest, evidence, adapter_path):
        async with self._lock:
            if self._candidate is not None:
                raise ValueError("Rollback before replacing candidate")
            data = qualify(manifest, trusted_digest, evidence, adapter_path)
            candidate = await asyncio.to_thread(load_offline_adapter, data)
            # Operational smoke tests only, not independent quality evidence.
            for question, expected in (("Return only the exact number: 2 + 3", "5"),
                                       ("Réponds uniquement par le nombre : 9 - 4", "5")):
                result = await candidate.generate(ModelRequest(question, 32))
                if numeric(result.text) != numeric(expected):
                    raise ValueError("Candidate smoke test failed")
            self._candidate = candidate

    async def rollback(self):
        async with self._lock:
            self._candidate = None

    async def generate(self, request):
        async with self._lock:
            if self._candidate is not None:
                try:
                    response = await self._candidate.generate(request)
                    if not isinstance(response, ModelResponse) or not response.text.strip():
                        raise ProviderError("Invalid candidate response")
                    return response
                except (ProviderError, RuntimeError, MemoryError):
                    self._candidate = None
            return await self._baseline.generate(request)
