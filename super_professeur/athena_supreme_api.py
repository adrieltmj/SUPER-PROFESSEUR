from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request,Query
from pydantic import BaseModel,Field

class Start(BaseModel):
    skill:Literal["proportionality","critical","design"]
class Submission(BaseModel):
    answers:dict[str,str]=Field(min_length=2,max_length=6)

def build_supreme_router(engine,current_user,limit):
    router=APIRouter(prefix="/v3/athena/supreme",tags=["athena-supreme"])
    @router.get("/profile")
    def profile(request:Request,user=Depends(current_user)):
        limit(request,"supreme-profile");return engine.profile(user["id"])
    @router.get("/plan")
    def plan(request:Request,minutes:int=Query(30,ge=10,le=90),user=Depends(current_user)):
        limit(request,"supreme-plan");return engine.plan(user["id"],minutes)
    @router.post("/practice",status_code=201)
    def start(data:Start,request:Request,user=Depends(current_user)):
        limit(request,"supreme-start")
        try:return engine.start(user["id"],data.skill)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/practice/{ident}")
    def get(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"supreme-get")
        try:return engine.get(user["id"],ident)
        except LookupError:raise HTTPException(404,"Practice unavailable")
    @router.post("/practice/{ident}/hint")
    def hint(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"supreme-hint")
        try:return engine.hint(user["id"],ident)
        except LookupError:raise HTTPException(404,"Practice unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/practice/{ident}/submit")
    def submit(ident:str,data:Submission,request:Request,user=Depends(current_user)):
        limit(request,"supreme-submit")
        try:return engine.submit(user["id"],ident,data.answers)
        except LookupError:raise HTTPException(404,"Practice unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.delete("/history")
    def clear(request:Request,user=Depends(current_user)):
        limit(request,"supreme-clear");return {"deleted":engine.clear(user["id"])}
    return router
