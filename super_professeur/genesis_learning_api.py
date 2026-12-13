"""Authenticated research practice API; no answer keys in issue or progress."""
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .genesis_learning import ResearchPracticeError

class ResearchAttempt(BaseModel):
    stage:int=Field(ge=1,le=3,strict=True)
    response:dict[str,str|bool]=Field(min_length=2,max_length=4)

def build_research_router(practice,current_user,limit):
    router=APIRouter(prefix="/v1/science/research-practice",tags=["research-practice"])

    @router.post("",status_code=201)
    def issue(request:Request,user=Depends(current_user)):
        limit(request,"research-practice-issue")
        try:return practice.issue(user["id"])
        except ResearchPracticeError as exc:raise HTTPException(422,str(exc))

    @router.get("")
    def active(user=Depends(current_user)):
        return practice.active(user["id"])

    @router.post("/{ident}/attempt")
    def attempt(ident:str,data:ResearchAttempt,request:Request,user=Depends(current_user)):
        limit(request,"research-practice-attempt")
        try:return practice.submit(user["id"],ident,data.stage,data.response)
        except LookupError:raise HTTPException(404,"Research exercise unavailable")
        except ResearchPracticeError as exc:raise HTTPException(422,str(exc))

    @router.get("/{ident}")
    def progress(ident:str,user=Depends(current_user)):
        try:return practice.progress(user["id"],ident)
        except LookupError:raise HTTPException(404,"Research exercise unavailable")
    return router
