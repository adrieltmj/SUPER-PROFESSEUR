from typing import Literal,Any
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .athena_inquiry import experiment_plan,experiment_review

class Plan(BaseModel):
    object_length:str=Field(max_length=64)
    prediction:str=Field(max_length=64)
    tolerance:str=Field(max_length=64)
class Review(BaseModel):
    plan:dict[str,Any]
    readings:list[str]=Field(min_length=3,max_length=3)
class Start(BaseModel):
    kind:Literal["experiment","design","critical"]
class Submission(BaseModel):
    answers:dict[str,str]=Field(min_length=3,max_length=4)

def build_inquiry_router(inquiry,current_user,limit):
    router=APIRouter(prefix="/v3/athena/inquiry",tags=["athena-inquiry"])
    @router.post("/experiment/plan")
    def plan(data:Plan,request:Request,user=Depends(current_user)):
        limit(request,"inquiry-plan")
        try:return experiment_plan(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/experiment/review")
    def review(data:Review,request:Request,user=Depends(current_user)):
        limit(request,"inquiry-review")
        try:return experiment_review(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/challenges",status_code=201)
    def start(data:Start,request:Request,user=Depends(current_user)):
        limit(request,"inquiry-start")
        try:return inquiry.start(user["id"],data.kind)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/challenges/{ident}")
    def get(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"inquiry-get")
        try:return inquiry.get(user["id"],ident)
        except LookupError:raise HTTPException(404,"Challenge unavailable")
    @router.post("/challenges/{ident}/hint")
    def hint(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"inquiry-hint")
        try:return inquiry.hint(user["id"],ident)
        except LookupError:raise HTTPException(404,"Challenge unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/challenges/{ident}/submit")
    def submit(ident:str,data:Submission,request:Request,user=Depends(current_user)):
        limit(request,"inquiry-submit")
        try:return inquiry.submit(user["id"],ident,data.answers)
        except LookupError:raise HTTPException(404,"Challenge unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/assessment")
    def assessment(request:Request,user=Depends(current_user)):
        limit(request,"inquiry-assessment");return inquiry.assessment(user["id"])
    @router.delete("/history")
    def clear(request:Request,user=Depends(current_user)):
        limit(request,"inquiry-clear");return {"deleted":inquiry.clear(user["id"])}
    return router
