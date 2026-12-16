"""Opt-in V7 HTTP interface. No provider, training or qualification activation."""
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from .sapiens_v7_athena import guided
from .sapiens_v7_guard_integration import evaluate_reviewed
from .sapiens_v7_prometheus import protocol, audit


class StrictInput(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Event(StrictInput):
    action: Literal['attempt', 'hint', 'reveal']
    answer: str | None = Field(default=None, max_length=64)


class LessonInput(StrictInput):
    family: Literal['flow','inventory','net_revenue','percentage','capacity','weighted_mean','uncertainty']
    seed: int = Field(ge=0, le=999)
    events: list[Event] = Field(default_factory=list, max_length=24)


class Requirement(StrictInput):
    unit: str = Field(min_length=1, max_length=32)
    domain: Literal['any','positive','nonnegative']


class Evidence(StrictInput):
    field: str = Field(min_length=1, max_length=40)
    value: str = Field(min_length=1, max_length=64)
    unit: str = Field(min_length=1, max_length=32)
    source: str = Field(min_length=1, max_length=80)


class CalculationInput(StrictInput):
    question: str = Field(min_length=1, max_length=2000)
    raw: str = Field(min_length=1, max_length=1024)
    requirements: dict[str, Requirement] = Field(min_length=1, max_length=32)
    evidence: list[Evidence] = Field(max_length=64)
    quantity_fields: dict[str, str] = Field(min_length=1, max_length=32)
    allow_percent: bool = False


class Condition(StrictInput):
    id: str = Field(min_length=1, max_length=40)
    unit: str = Field(min_length=1, max_length=512)
    lower: str = Field(min_length=1, max_length=100)
    upper: str = Field(min_length=1, max_length=100)


class ProtocolInput(StrictInput):
    hypothesis: str = Field(min_length=1, max_length=512)
    method: str = Field(min_length=1, max_length=512)
    conditions: list[Condition] = Field(min_length=2, max_length=8)
    minimum_groups: int = Field(default=2, ge=2, le=32)


class CommittedProtocol(ProtocolInput):
    protocol_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')


class Observation(StrictInput):
    id: str = Field(min_length=1, max_length=40)
    group: str = Field(min_length=1, max_length=40)
    condition: str = Field(min_length=1, max_length=40)
    unit: str = Field(min_length=1, max_length=512)
    value: str = Field(min_length=1, max_length=100)
    uncertainty: str = Field(min_length=1, max_length=100)
    source_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    protocol_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')


class AuditInput(StrictInput):
    protocol: CommittedProtocol
    observations: list[Observation] = Field(max_length=256)
    protocol_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    evidence_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')


def build_v7_router(current_user, limit):
    router = APIRouter(prefix='/v1/sapiens/v7', tags=['sapiens-v7'], dependencies=[Depends(current_user)])

    @router.get('/status')
    def status(request: Request):
        limit(request, 'sapiens-v7-status')
        return dict(scope='offline_tools', neural_qualification=False, release_ready=False,
                    training_enabled=False, evaluation_enabled=False, model_calls=0)

    @router.post('/athena/guided')
    def athena(data: LessonInput, request: Request):
        limit(request, 'sapiens-v7-athena')
        try:
            return guided(data.family, data.seed, [e.model_dump(exclude_unset=True) for e in data.events])
        except ValueError:
            raise HTTPException(422, 'Invalid lesson history') from None

    @router.post('/calculation/check')
    def calculation(data: CalculationInput, request: Request):
        limit(request, 'sapiens-v7-calculation')
        try:
            result = evaluate_reviewed(**data.model_dump())
        except ValueError:
            raise HTTPException(422, 'Invalid calculation input') from None
        # Client assertions are not independent review or authenticated model output.
        return dict(result, evidence_origin='client_declared', independent_review_verified=False,
                    source_authenticated=False, model_calls=0)

    @router.post('/prometheus/protocol')
    def create_protocol(data: ProtocolInput, request: Request):
        limit(request, 'sapiens-v7-science')
        try:
            return protocol(**data.model_dump())
        except ValueError:
            raise HTTPException(422, 'Invalid protocol') from None

    @router.post('/prometheus/audit')
    def audit_protocol(data: AuditInput, request: Request):
        limit(request, 'sapiens-v7-science')
        try:
            return audit(data.protocol.model_dump(), [o.model_dump() for o in data.observations],
                         protocol_sha256=data.protocol_sha256, evidence_sha256=data.evidence_sha256)
        except ValueError:
            raise HTTPException(422, 'Invalid scientific evidence or commitment') from None

    return router
