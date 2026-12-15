from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Query,Request
from pydantic import BaseModel,Field,StrictInt

class Issue(BaseModel):
    module:Literal["calculus","linear_algebra","mechanics","electrical","technical_design","algorithm"]
    level:StrictInt=Field(ge=1,le=2)
class Submission(BaseModel):
    answers:dict[str,str]=Field(min_length=2,max_length=3)

def build_master_router(master,current_user,limit):
    router=APIRouter(prefix="/v3/athena/master",tags=["athena-master"])
    @router.get("/profile")
    def profile(request:Request,user=Depends(current_user)):
        limit(request,"master-profile");return master.profile(user["id"])
    @router.get("/plan")
    def plan(request:Request,track:Literal["university","professional","mixed"]="mixed",minutes:int=Query(30,ge=10,le=90),user=Depends(current_user)):
        limit(request,"master-plan");return master.plan(user["id"],track,minutes)
    @router.post("/tasks",status_code=201)
    def issue(data:Issue,request:Request,user=Depends(current_user)):
        limit(request,"master-issue")
        try:return master.issue(user["id"],**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/tasks/{ident}/hint")
    def hint(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"master-hint")
        try:return master.hint(user["id"],ident)
        except LookupError:raise HTTPException(404,"Task unavailable")
    @router.post("/tasks/{ident}/submit")
    def submit(ident:str,data:Submission,request:Request,user=Depends(current_user)):
        limit(request,"master-submit")
        try:return master.submit(user["id"],ident,data.answers)
        except LookupError:raise HTTPException(404,"Task unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.delete("/history")
    def clear(request:Request,user=Depends(current_user)):
        limit(request,"master-clear");return {"deleted":master.clear(user["id"])}
    return router
