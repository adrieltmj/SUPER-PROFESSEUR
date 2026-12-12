"""Authenticated core endpoints; knowledge import remains operator-only."""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from .intelligence import teach,research
from .practice import PracticeError

class Topic(BaseModel):
    topic: str=Field(min_length=2,max_length=300)
    domain: str | None=Field(default=None,max_length=80)

class Skill(BaseModel):
    skill: str=Field(min_length=1,max_length=80)

class Response(BaseModel):
    response: str=Field(min_length=1,max_length=200)

def build_core_router(knowledge,practice,current_user,limit):
    router=APIRouter(prefix="/v1",tags=["intelligence-core"])

    @router.get("/knowledge/search")
    def search(q: str=Query(min_length=2,max_length=300),domain: str | None=Query(default=None,max_length=80),user=Depends(current_user)):
        return {"results":[d.public() for d in knowledge.search(q,domain)],"scope":"local_curated_corpus"}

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

    return router
