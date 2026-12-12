from typing import Any,Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .sapiens import Step,ReasoningError,execute_plan,decompose
from .sapiens_context import ContextError
from .intelligence import teach
from .sapiens_benchmark import benchmark
from .sapiens_planner import propose_plan
from .providers import ProviderError
from starlette.concurrency import run_in_threadpool

class ContextInput(BaseModel):
    topic: str=Field(min_length=2,max_length=300)
    domain: str | None=Field(default=None,max_length=80)

class PlanStep(BaseModel):
    id: str=Field(min_length=1,max_length=40)
    tool: Literal["arithmetic","linear","linear_system","statistics","logic","science","retrieve"]
    inputs: dict[str,Any]
    dependencies: list[str]=Field(default_factory=list,max_length=12)

class PlanInput(BaseModel):
    steps: list[PlanStep]=Field(min_length=1,max_length=12)

def build_sapiens_router(knowledge,context,current_user,limit,provider=None):
    router=APIRouter(prefix="/v1/sapiens",tags=["sapiens"])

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
