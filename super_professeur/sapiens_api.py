from typing import Any,Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .sapiens import Step,ReasoningError,execute_plan,decompose
from .sapiens_context import ContextError
from .intelligence import teach
from .sapiens_benchmark import benchmark
from .sapiens_planner import propose_plan
from .providers import ProviderError
from .sapiens_compact import propose_compact
from .sapiens_audit import report as acceptance_report
from .hybrid import answer_question
from .sapiens_context_results import ContextConflict
from .math_tools import rational
from .sapiens_symbolic import transform,polynomial_identity,quadratic,linear_proof
from .sapiens_proofs import proof as logical_proof,consistency
from .sapiens_causal import CausalModel,compare as compare_causal,compare_hypotheses
from starlette.concurrency import run_in_threadpool

from .sapiens_absolute_reasoning import solve as absolute_reason

class AbsoluteReasonInput(BaseModel):
    model:Literal["electric_lift","water_pump","battery_resistor"]
    facts:dict[str,str]=Field(min_length=1,max_length=8)
    candidate:dict[str,Any]|None=Field(default=None,max_length=8)

class ContextInput(BaseModel):
    topic: str=Field(min_length=2,max_length=300)
    domain: str | None=Field(default=None,max_length=80)

class AskInput(BaseModel):
    question: str=Field(min_length=1,max_length=300)
    context_id: str | None=Field(default=None,max_length=80)

class WordProblemInput(BaseModel):
    question: str=Field(min_length=1,max_length=2000)

class DimensionInput(BaseModel):
    quantities: list[dict[str,str]]=Field(min_length=1,max_length=32)
    expression: str=Field(min_length=1,max_length=300)
    target_unit: str=Field(min_length=1,max_length=16)

class PolynomialInput(BaseModel):
    operation: Literal["add","multiply","derivative","identity"]
    left: list[str]=Field(min_length=1,max_length=13)
    right: list[str] | None=Field(default=None,max_length=13)

class QuadraticInput(BaseModel):
    a: str=Field(max_length=64)
    b: str=Field(max_length=64)
    c: str=Field(max_length=64)

class ProofInput(BaseModel):
    initial: list[str]=Field(min_length=3,max_length=3)
    steps: list[dict[str,Any]]=Field(min_length=1,max_length=12)

class PremiseInput(BaseModel):
    premises: list[Any]=Field(max_length=12)

class LogicalProofInput(PremiseInput):
    conclusion: Any
    steps: list[dict[str,Any]]=Field(min_length=1,max_length=12)

class CausalInput(BaseModel):
    noise: dict[str,str]
    equations: dict[str,Any]
    outcome: str=Field(min_length=1,max_length=16)

class CausalQuery(CausalInput):
    observe: dict[str,Any]=Field(default_factory=dict)
    intervene: dict[str,Any]=Field(default_factory=dict)
    mode: Literal["interventional","counterfactual"]="interventional"

class CausalCompare(CausalInput):
    treatment: str=Field(min_length=1,max_length=16)

class HypothesesInput(BaseModel):
    hypotheses: list[dict[str,Any]]=Field(min_length=2,max_length=4)
    outcome: str=Field(min_length=1,max_length=16)
    treatment: str=Field(min_length=1,max_length=16)

class PlanStep(BaseModel):
    id: str=Field(min_length=1,max_length=40)
    tool: Literal["arithmetic","linear","linear_system","statistics","logic","science","retrieve"]
    inputs: dict[str,Any]
    dependencies: list[str]=Field(default_factory=list,max_length=12)

class PlanInput(BaseModel):
    steps: list[PlanStep]=Field(min_length=1,max_length=12)

def build_sapiens_router(knowledge,context,current_user,limit,provider=None,context_results=None):
    router=APIRouter(prefix="/v1/sapiens",tags=["sapiens"])

    @router.post("/absolute/reason")
    def absolute_reasoning(data:AbsoluteReasonInput,request:Request,user=Depends(current_user)):
        limit(request,"sapiens-absolute-reason")
        try:return absolute_reason(**data.model_dump())
        except (ValueError,TypeError,RecursionError):raise HTTPException(422,"Invalid multidisciplinary problem or candidate")

    @router.post("/ask")
    def ask(data: AskInput,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-ask")
        previous,revision=None,0
        if data.context_id:
            try:previous,revision=context_results.read(user["id"],data.context_id)
            except LookupError:raise HTTPException(404,"Context unavailable")
        result=answer_question(data.question,knowledge,previous)
        if data.context_id and result.get("status")=="solved" and result.get("numeric"):
            try:rational(result["answer"])
            except ValueError:
                result["context_saved"]=False
                return result
            try:result["context_revision"]=context_results.write(user["id"],data.context_id,result["answer"],revision)
            except ContextConflict:raise HTTPException(409,"Context changed; retry")
            except LookupError:raise HTTPException(404,"Context unavailable")
            result["context_saved"]=True
        return result

    @router.post("/causal/hypotheses")
    def causal_hypotheses(data: HypothesesInput,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-causal")
        try:return compare_hypotheses(data.hypotheses,data.outcome,data.treatment)
        except ValueError as exc:raise HTTPException(422,str(exc))

    @router.post("/causal/query")
    def causal_query(data: CausalQuery,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-causal")
        try:return CausalModel(data.noise,data.equations).query(data.outcome,data.observe,data.intervene,data.mode)
        except ValueError as exc:raise HTTPException(422,str(exc))

    @router.post("/causal/compare")
    def causal_compare(data: CausalCompare,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-causal")
        try:return compare_causal(data.noise,data.equations,data.outcome,data.treatment)
        except ValueError as exc:raise HTTPException(422,str(exc))

    @router.post("/logic/consistency")
    def check_consistency(data: PremiseInput,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-logic")
        try:return consistency(data.premises)
        except ReasoningError as exc:raise HTTPException(422,str(exc))

    @router.post("/logic/proof")
    def check_proof(data: LogicalProofInput,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-logic")
        try:return logical_proof(data.premises,data.conclusion,data.steps)
        except ReasoningError as exc:raise HTTPException(422,str(exc))

    @router.post("/symbolic/polynomial")
    def symbolic(data: PolynomialInput,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-symbolic")
        try:
            if data.operation=="identity":return polynomial_identity(data.left,data.right)
            return transform(data.operation,data.left,data.right)
        except ValueError as exc:raise HTTPException(422,str(exc))

    @router.post("/symbolic/quadratic")
    def roots(data: QuadraticInput,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-symbolic")
        try:return quadratic(data.a,data.b,data.c)
        except ValueError as exc:raise HTTPException(422,str(exc))

    @router.post("/symbolic/proof")
    def proof(data: ProofInput,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-symbolic")
        try:return linear_proof(data.initial,data.steps)
        except ValueError as exc:raise HTTPException(422,str(exc))

    @router.post("/dimensions/extract")
    def dimensions_extract(data: WordProblemInput,request: Request,user=Depends(current_user)):
        from .sapiens_dimensions import extract_quantities
        limit(request,"sapiens-dimensions")
        try:return extract_quantities(data.question)
        except ValueError as exc:raise HTTPException(422,str(exc))

    @router.post("/dimensions/calculate")
    def dimensions_calculate(data: DimensionInput,request: Request,user=Depends(current_user)):
        from .sapiens_dimensions import calculate
        limit(request,"sapiens-dimensions")
        try:return calculate(data.quantities,data.expression,data.target_unit)
        except ValueError as exc:raise HTTPException(422,str(exc))

    @router.post("/select-plan")
    async def select_plan(data: WordProblemInput,request: Request,user=Depends(current_user)):
        if provider is None:raise HTTPException(503,"Local model disabled")
        await run_in_threadpool(limit,request,"sapiens-select-plan")
        from .sapiens_choices import propose
        try:return await propose(provider,data.question)
        except ReasoningError as exc:raise HTTPException(422,str(exc))

    @router.post("/indexed-plan")
    async def indexed_plan(data: WordProblemInput,request: Request,user=Depends(current_user)):
        if provider is None:raise HTTPException(503,"Local model disabled")
        await run_in_threadpool(limit,request,"sapiens-indexed-plan")
        from .sapiens_indexed import propose
        try:return await propose(provider,data.question)
        except ReasoningError as exc:raise HTTPException(422,str(exc))

    @router.post("/word-plan")
    async def word_plan(data: WordProblemInput,request: Request,user=Depends(current_user)):
        if provider is None:raise HTTPException(503,"Local model disabled")
        await run_in_threadpool(limit,request,"sapiens-word-plan")
        try:return await provider.word_plan(data.question)
        except ReasoningError as exc:raise HTTPException(422,str(exc))

    @router.post("/staged-plan")
    async def staged(data: ContextInput,request: Request,user=Depends(current_user)):
        if provider is None:raise HTTPException(503,"Local model disabled")
        await run_in_threadpool(limit,request,"sapiens-staged-plan")
        try:return await provider.staged_plan(data.topic)
        except ReasoningError as exc:raise HTTPException(422,str(exc))

    @router.get("/acceptance")
    def acceptance(user=Depends(current_user)):
        return acceptance_report()

    @router.post("/guarded-plan")
    async def guarded_plan(data: ContextInput,request: Request,user=Depends(current_user)):
        if provider is None:raise HTTPException(503,"Local model disabled")
        await run_in_threadpool(limit,request,"sapiens-guarded-plan")
        try:return await provider.guarded_plan(data.topic)
        except ReasoningError as exc:raise HTTPException(422,str(exc))

    @router.post("/compact-plan")
    async def compact_plan(data: ContextInput,request: Request,user=Depends(current_user)):
        if provider is None:raise HTTPException(503,"Local model disabled")
        await run_in_threadpool(limit,request,"sapiens-compact-plan")
        try:return await propose_compact(provider,data.topic)
        except ProviderError:raise HTTPException(503,"Local model unavailable")
        except ReasoningError as exc:raise HTTPException(422,str(exc))

    @router.get("/benchmark")
    def run_benchmark(request: Request,user=Depends(current_user)):
        limit(request,"sapiens-benchmark")
        return benchmark(knowledge)

    @router.post("/reason")
    def reason(data: PlanInput,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-reason")
        try:
            return execute_plan([Step(s.id,s.tool,s.inputs,tuple(s.dependencies)) for s in data.steps],knowledge)
        except ReasoningError as exc: raise HTTPException(422,str(exc))

    @router.post("/decompose")
    def plan(data: ContextInput,user=Depends(current_user)):
        try: return decompose(data.topic,data.domain)
        except ReasoningError as exc: raise HTTPException(422,str(exc))

    @router.post("/model-plan")
    async def model_plan(data: ContextInput,request: Request,user=Depends(current_user)):
        if provider is None:
            raise HTTPException(503,"Local model disabled")
        await run_in_threadpool(limit,request,"sapiens-model-plan")
        try:return await propose_plan(provider,data.topic)
        except ProviderError:raise HTTPException(503,"Local model unavailable")
        except ReasoningError as exc:raise HTTPException(422,str(exc))

    @router.post("/contexts",status_code=201)
    def create(data: ContextInput,request: Request,user=Depends(current_user)):
        limit(request,"sapiens-context")
        try: return context.create(user["id"],data.topic,data.domain)
        except ContextError as exc: raise HTTPException(422,str(exc))

    @router.get("/contexts/{ident}")
    def get(ident: str,user=Depends(current_user)):
        try:return context.get(user["id"],ident)
        except LookupError:raise HTTPException(404,"Context unavailable")

    @router.put("/contexts/{ident}")
    def update(ident: str,data: ContextInput,user=Depends(current_user)):
        try:return context.update(user["id"],ident,data.topic,data.domain)
        except LookupError:raise HTTPException(404,"Context unavailable")
        except ContextError as exc:raise HTTPException(422,str(exc))

    @router.delete("/contexts/{ident}")
    def delete(ident: str,user=Depends(current_user)):
        try:context.delete(user["id"],ident)
        except LookupError:raise HTTPException(404,"Context unavailable")
        return {"deleted":True}

    @router.get("/contexts/{ident}/teach")
    def contextual_teach(ident: str,user=Depends(current_user)):
        try:c=context.get(user["id"],ident)
        except LookupError:raise HTTPException(404,"Context unavailable")
        return teach(knowledge,c["topic"],c["domain"])

    return router
