"""Authenticated core endpoints; knowledge import remains operator-only."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from .intelligence import teach,research
from .practice import PracticeError
from .math_tools import solve_linear
from .providers import draft_explanation,ProviderError
from .academy_knowledge import concept_map,concept_detail

class Topic(BaseModel):
    topic: str=Field(min_length=2,max_length=300)
    domain: str | None=Field(default=None,max_length=80)

class Skill(BaseModel):
    skill: str=Field(min_length=1,max_length=80)

class Response(BaseModel):
    response: str=Field(min_length=1,max_length=200)

class Equation(BaseModel):
    a: str=Field(max_length=64)
    b: str=Field(max_length=64)
    c: str=Field(max_length=64)

def build_core_router(knowledge,practice,current_user,limit,provider=None):
    router=APIRouter(prefix="/v1",tags=["intelligence-core"])

    @router.get("/knowledge/search")
    def search(q: str=Query(min_length=2,max_length=300),domain: str | None=Query(default=None,max_length=80),user=Depends(current_user)):
        return {"results":[d.public() for d in knowledge.search(q,domain)],"scope":"local_curated_corpus"}

    @router.get("/knowledge/map")
    def knowledge_map(request: Request,domain: str | None=Query(default=None,max_length=80),offset: int=Query(0,ge=0,le=1000),page_size: int=Query(120,ge=1,le=120,alias="limit"),user=Depends(current_user)):
        limit(request,"knowledge-map")
        return concept_map(knowledge,domain,offset,page_size)

    @router.get("/knowledge/concepts/{ident}")
    def knowledge_concept(ident: str,request: Request,user=Depends(current_user)):
        limit(request,"knowledge-concept")
        if len(ident)>80:
            raise HTTPException(404,"Concept unavailable")
        try:
            return concept_detail(knowledge,ident)
        except LookupError:
            raise HTTPException(404,"Concept unavailable")

    @router.post("/tutor")
    def tutor(data: Topic,request: Request,user=Depends(current_user)):
        limit(request,"tutor")
        return teach(knowledge,data.topic,data.domain)

    @router.post("/research/plan")
    def plan(data: Topic,request: Request,user=Depends(current_user)):
        limit(request,"research-plan")
        return research(knowledge,data.topic)

    @router.post("/practice",status_code=201)
    def issue(data: Skill,request: Request,user=Depends(current_user)):
        limit(request,"practice-issue")
        try:
            return practice.issue(user["id"],data.skill)
        except PracticeError as exc:
            raise HTTPException(400,str(exc))

    @router.post("/practice/{ident}/submit")
    def submit(ident: str,data: Response,user=Depends(current_user)):
        try:
            return practice.submit(user["id"],ident,data.response)
        except PracticeError:
            raise HTTPException(404,"Exercise unavailable")

    @router.get("/profile")
    def profile(user=Depends(current_user)):
        return practice.recommend(user["id"])

    @router.post("/math/linear")
    def linear(data: Equation,user=Depends(current_user)):
        try:
            return solve_linear(data.a,data.b,data.c)
        except ValueError as exc:
            raise HTTPException(422,str(exc))

    @router.post("/model/draft")
    async def model_draft(data: Topic,request: Request,user=Depends(current_user)):
        if provider is None:
            raise HTTPException(503,"Local model disabled")
        # The database rate limiter is synchronous; run it off the event loop.
        from starlette.concurrency import run_in_threadpool
        limit_result=await run_in_threadpool(limit,request,"model-draft")
        try:
            return await draft_explanation(provider,knowledge,data.topic,data.domain)
        except ProviderError:
            raise HTTPException(503,"Local model unavailable")

    return router
