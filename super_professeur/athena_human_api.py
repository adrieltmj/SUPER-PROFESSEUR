from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request,Query
from pydantic import BaseModel,Field
from .athena_curriculum import course
from .athena_reasoning_assessment import assess_equation
from .athena_professional import design_workshop,alternatives
from .athena_autonomy import assess

class ProofStep(BaseModel):
    operation:Literal["add_both","multiply_both","divide_both"]
    value:str=Field(max_length=64)
    state:list[str]=Field(min_length=3,max_length=3)
class EquationAssessment(BaseModel):
    initial:list[str]=Field(min_length=3,max_length=3)
    steps:list[ProofStep]=Field(min_length=1,max_length=12)
    answer:str=Field(max_length=64)
class Dimensions(BaseModel):
    length:str=Field(max_length=64)
    width:str=Field(max_length=64)
    height:str=Field(max_length=64)
class Workshop(Dimensions):
    density:str=Field(max_length=64)
class Alternatives(BaseModel):
    target_volume_mm3:str=Field(max_length=64)
    max_length_mm:str=Field(max_length=64)
    max_width_mm:str=Field(max_length=64)
    max_height_mm:str=Field(max_length=64)
    candidates:list[Dimensions]=Field(min_length=2,max_length=12)
class Autonomy(BaseModel):
    project_ids:list[str]=Field(min_length=1,max_length=12)

def build_human_router(athena,socratic,current_user,limit):
    router=APIRouter(prefix="/v3/athena/human",tags=["athena-human"])
    @router.get("/course")
    def curriculum(request:Request,track:Literal["mathematics","physics","electricity","computing","general"]="general",minutes:int=Query(20,ge=10,le=60),user=Depends(current_user)):
        limit(request,"athena-curriculum")
        return course(athena,user["id"],track,minutes)
    @router.post("/reasoning")
    def reasoning(data:EquationAssessment,request:Request,user=Depends(current_user)):
        limit(request,"athena-reasoning")
        try:return assess_equation(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/workshop")
    def workshop(data:Workshop,request:Request,user=Depends(current_user)):
        limit(request,"athena-workshop")
        try:return design_workshop(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/alternatives")
    def creativity(data:Alternatives,request:Request,user=Depends(current_user)):
        limit(request,"athena-alternatives")
        try:return alternatives(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/autonomy")
    def autonomy(data:Autonomy,request:Request,user=Depends(current_user)):
        limit(request,"athena-autonomy")
        try:return assess(socratic,user["id"],data.project_ids)
        except LookupError:raise HTTPException(404,"Project unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    return router
