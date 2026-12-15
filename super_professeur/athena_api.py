from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field,StrictInt
class Issue(BaseModel):
    skill:Literal["arithmetic","equations","speed","energy","electricity","algorithm"]
    level:StrictInt=Field(1,ge=1,le=2)
class Answer(BaseModel):
    response:str=Field(min_length=1,max_length=64)

def build_athena_router(athena,current_user,limit):
    router=APIRouter(prefix="/v3/athena",tags=["athena"])
    @router.get("/profile")
    def profile(request:Request,user=Depends(current_user)):
        limit(request,"athena-profile")
        return athena.profile(user["id"])
    @router.post("/exercises",status_code=201)
    def issue(data:Issue,request:Request,user=Depends(current_user)):
        limit(request,"athena-issue")
        try:return athena.issue(user["id"],**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/exercises/{ident}/hint")
    def hint(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"athena-hint")
        try:return athena.hint(user["id"],ident)
        except LookupError:raise HTTPException(404,"Exercise unavailable")
    @router.post("/exercises/{ident}/answer")
    def answer(ident:str,data:Answer,request:Request,user=Depends(current_user)):
        limit(request,"athena-answer")
        try:return athena.submit(user["id"],ident,data.response)
        except LookupError:raise HTTPException(404,"Exercise unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/history")
    def history(request:Request,user=Depends(current_user)):
        limit(request,"athena-history")
        return athena.history(user["id"])
    @router.delete("/history")
    def clear(request:Request,user=Depends(current_user)):
        limit(request,"athena-clear")
        return {"deleted":athena.clear(user["id"])}
    return router
