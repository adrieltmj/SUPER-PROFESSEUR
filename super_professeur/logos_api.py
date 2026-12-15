from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .logos_reasoning import plan
from .logos_hybrid import answer
from .logos_proofs import division,verify

class Goal(BaseModel):
    goal:Literal["kinetic_energy","series_power","weighted_mean","linear_equation"]
    inputs:dict[str,str]
    allow_model:bool=False
class Polynomial(BaseModel):
    dividend:list[str]=Field(min_length=1,max_length=13)
    divisor:list[str]=Field(min_length=1,max_length=13)
class Certificate(Polynomial):
    quotient:list[str]=Field(min_length=1,max_length=13)
    remainder:list[str]=Field(min_length=1,max_length=13)

def build_logos_router(provider,current_user,limit):
    router=APIRouter(prefix="/v3/logos",tags=["logos"])
    @router.post("/plan")
    def planning(data:Goal,request:Request,user=Depends(current_user)):
        limit(request,"logos-plan")
        try:return plan(data.goal,data.inputs)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/solve")
    async def solving(data:Goal,request:Request,user=Depends(current_user)):
        limit(request,"logos-solve")
        try:return await answer(data.goal,data.inputs,provider,allow_model=data.allow_model)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/polynomial/divide")
    def divide(data:Polynomial,request:Request,user=Depends(current_user)):
        limit(request,"logos-division")
        try:return division(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/polynomial/verify")
    def check(data:Certificate,request:Request,user=Depends(current_user)):
        limit(request,"logos-certificate")
        try:return verify(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    return router
