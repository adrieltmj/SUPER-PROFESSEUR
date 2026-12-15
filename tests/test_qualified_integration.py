import asyncio
import copy
import pytest
from super_professeur.contracts import ModelRequest, ModelResponse
from super_professeur.providers import ProviderError
from super_professeur.sapiens_independent_eval import freeze, digest
from super_professeur import sapiens_qualified_integration as integration


@pytest.fixture
def package(tmp_path):
    cases = [{"id": str(i), "question": "Integration fixture " + str(i),
              "language": ("fr", "en")[i % 2],
              "domain": ("arithmetic", "algebra", "measurement")[i % 3]}
             for i in range(60)]
    refs = {c["id"]: "731" for c in cases}
    frozen = freeze(cases, refs)
    def report(wrong):
        return {"cases_sha256": frozen["cases_sha256"],
                "records": [{"id": c["id"], "completed": True,
                             "output": "0" if i < wrong else "731"}
                            for i, c in enumerate(cases)]}
    evidence = {"cases": cases, "references": refs, "manifest": frozen,
                "baseline": report(20), "candidate": report(0)}
    # Dummy bytes and fake reviewer are unit fixtures, never model evidence.
    path = tmp_path / "adapter.safetensors"
    path.write_bytes(b"fixture only")
    manifest = {"model": integration.MODEL, "revision": integration.REVISION,
                "rank": integration.RANK, "alpha": integration.ALPHA,
                "adapter_sha256": integration.sha256(path.read_bytes()),
                "evidence_sha256": digest(evidence),
                "candidate_report_sha256": digest(evidence["candidate"]),
                "review": {"reviewer": "fixture reviewer", "approved": True,
                           "areas": {k: True for k in integration.REVIEW_AREAS}}}
    return manifest, evidence, path


def test_qualification_binding(package):
    m, e, p = package
    assert integration.qualify(m, digest(m), e, p) == p.read_bytes()


@pytest.mark.parametrize("kind", ["pin", "bytes", "evidence", "review", "revision", "score"])
def test_fail_closed(package, kind):
    m, e, p = package
    pin = digest(m)
    if kind == "pin":
        pin = "0"*64
    elif kind == "bytes":
        p.write_bytes(b"tampered bytes")
    elif kind == "evidence":
        e["candidate"]["records"][0]["output"] = "1"
    elif kind == "review":
        m["review"]["areas"]["safety"] = False
        pin = digest(m)
    elif kind == "revision":
        m["revision"] = "a"*40
        pin = digest(m)
    else:
        e["candidate"] = copy.deepcopy(e["baseline"])
        m["evidence_sha256"] = digest(e)
        m["candidate_report_sha256"] = digest(e["candidate"])
        pin = digest(m)
    with pytest.raises(ValueError):
        integration.qualify(m, pin, e, p)


class Provider:
    def __init__(self, name, output="5"):
        self.name, self.output, self.fail = name, output, False

    async def generate(self, request):
        if self.fail:
            raise ProviderError("fixture failure")
        return ModelResponse(self.output, self.name)


def test_activation_and_rollback(package, monkeypatch):
    m, e, p = package
    candidate = Provider("candidate")
    monkeypatch.setattr(integration, "load_offline_adapter", lambda data: candidate)
    async def run():
        router = integration.QualifiedRouter(Provider("baseline"))
        assert router.active == "baseline"
        await router.activate(m, digest(m), e, p)
        assert router.active == "candidate"
        assert (await router.generate(ModelRequest("test"))).provider == "candidate"
        await router.rollback()
        assert router.active == "baseline"
        await router.activate(m, digest(m), e, p)
        candidate.fail = True
        assert (await router.generate(ModelRequest("test"))).provider == "baseline"
        assert router.active == "baseline"
    asyncio.run(run())


def test_smoke_failure_preserves_baseline(package, monkeypatch):
    m, e, p = package
    monkeypatch.setattr(integration, "load_offline_adapter", lambda data: Provider("candidate", "0"))
    async def run():
        router = integration.QualifiedRouter(Provider("baseline"))
        with pytest.raises(ValueError):
            await router.activate(m, digest(m), e, p)
        assert router.active == "baseline"
    asyncio.run(run())


def test_no_baseline_no_activation():
    with pytest.raises(ValueError):
        integration.QualifiedRouter(None)


def test_bad_header_rejected_before_model_load(monkeypatch):
    # Reject malformed bytes even without optional neural dependencies.
    with pytest.raises(ValueError):
        integration.load_offline_adapter(b"bad header")


def test_runtime_failure_rolls_back(package, monkeypatch):
    m, e, p = package
    class Broken(Provider):
        async def generate(self, request):
            if self.fail:
                raise RuntimeError("simulated backend failure")
            return await super().generate(request)
    candidate = Broken("candidate")
    monkeypatch.setattr(integration, "load_offline_adapter", lambda data: candidate)
    async def run():
        router = integration.QualifiedRouter(Provider("baseline"))
        await router.activate(m, digest(m), e, p)
        candidate.fail = True
        assert (await router.generate(ModelRequest("test"))).provider == "baseline"
        assert router.active == "baseline"
    asyncio.run(run())
