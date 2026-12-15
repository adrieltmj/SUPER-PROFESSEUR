from typing import Any
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .omega_integration import execute

class PlanStep(BaseModel):
    id:str=Field(min_length=1,max_length=24)
    tool:str=Field(min_length=1,max_length=32)
    inputs:dict[str,Any]

class Plan(BaseModel):
    steps:list[PlanStep]=Field(min_length=1,max_length=4)

def build_omega_router(documents,review,athena,current_user,limit):
    router=APIRouter(prefix="/v3/omega",tags=["omega"])
    @router.post("/execute")
    def run(data:Plan,request:Request,user=Depends(current_user)):
        limit(request,"omega-execute")
        try:return execute([s.model_dump() for s in data.steps],owner=user["id"],documents=documents,review=review,athena=athena)
        except (ValueError,RecursionError):raise HTTPException(422,"Invalid plan")
    return router
