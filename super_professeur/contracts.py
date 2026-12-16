"""Stable boundary contracts. No unimplemented engine is advertised as operational."""
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

class EvidenceState(StrEnum):
    HYPOTHESIS = "hypothesis"
    SUPPORTED = "supported"
    INDEPENDENTLY_REPRODUCED = "independently_reproduced"
    REJECTED = "rejected"

@dataclass(frozen=True)
class Evidence:
    source: str
    method: str
    state: EvidenceState = EvidenceState.HYPOTHESIS
    reviewer: str | None = None

    def eligible_for_teaching_as_fact(self) -> bool:
        return (self.state == EvidenceState.INDEPENDENTLY_REPRODUCED
                and bool(self.source.strip() and self.method.strip() and self.reviewer and self.reviewer.strip()))

@dataclass(frozen=True)
class ModelRequest:
    instruction: str
    max_output_tokens: int = 512

    def __post_init__(self):
        if (not isinstance(self.instruction, str) or not self.instruction.strip()
                or type(self.max_output_tokens) is not int or not 1 <= self.max_output_tokens <= 4096):
            raise ValueError("Invalid model request")

@dataclass(frozen=True)
class ModelResponse:
    text: str
    provider: str

class ModelProvider(Protocol):
    async def generate(self, request: ModelRequest) -> ModelResponse: ...

@dataclass(frozen=True)
class Engine:
    name: str
    mission: str
    status: str
    dependencies: tuple[str, ...] = ()

ENGINES = (
    Engine("FOUNDATION", "API, persistence and identity", "implemented"),
    Engine("SAPIENS", "Bounded reasoning, logic, context and typed planning; live CPU inference confirmed, quality gates open", "prototype", ("FOUNDATION",)),
    Engine("ALEXANDRIA", "Bounded versioned corpus and local retrieval", "prototype", ("SAPIENS",)),
    Engine("ATHENA", "Adaptive pedagogy", "prototype", ("FOUNDATION",)),
    Engine("MNEMOSYNE", "Learner memory", "prototype", ("FOUNDATION",)),
    Engine("SOCRATES", "Independent assessment", "prototype", ("ATHENA",)),
    Engine("HEPHAESTUS", "Bounded mathematical laboratories", "prototype", ("FOUNDATION",)),
    Engine("VERITAS", "Provenance, reexecution and hypothesis quarantine; independent review pending", "prototype", ("FOUNDATION",)),
    Engine("PROMETHEUS", "Research plans and operator-triggered metadata acquisition", "prototype", ("ALEXANDRIA","VERITAS")),
    Engine("NEWTON", "Reproducible model calculations; discovery pending", "prototype", ("PROMETHEUS","HEPHAESTUS")),
    Engine("EVOLUTION", "Controlled learning", "contract_only", ("VERITAS","SOCRATES")),
    Engine("ARGUS", "Multimodality", "planned", ("FOUNDATION",)),
    Engine("TITAN", "Model training", "planned", ("SAPIENS","EVOLUTION")),
    Engine("AEGIS", "Production infrastructure", "planned", ("FOUNDATION",)),
    Engine("HUMANITY", "Global education ecosystem", "planned", ("ATHENA","AEGIS")),
)

def validate_registry(engines=ENGINES):
    mapping = {e.name:e for e in engines}
    if len(mapping) != len(engines):
        raise ValueError("Duplicate engine")
    active, done = set(), set()
    def visit(name):
        if name in active:
            raise ValueError("Circular engine dependency")
        if name in done:
            return
        if name not in mapping:
            raise ValueError("Unknown engine")
        active.add(name)
        for dep in mapping[name].dependencies:
            visit(dep)
        active.remove(name)
        done.add(name)
    for name in mapping:
        visit(name)

@dataclass(frozen=True)
class ReleaseGate:
    baseline: float
    candidate: float
    critical_failures: int
    independently_reviewed: bool
    rollback_available: bool

    def permits_release(self):
        return (0 <= self.baseline <= self.candidate <= 1
                and self.critical_failures == 0 and self.independently_reviewed
                and self.rollback_available)
