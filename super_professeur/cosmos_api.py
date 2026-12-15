from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field,StrictInt
from .cosmos_compute import system,minimize_quadratic,uncertainty

class LinearSystem(BaseModel):
    matrix:list[list[str]]=Field(min_length=1,max_length=12)
    vector:list[str]=Field(min_length=1,max_length=12)

class QuadraticBox(BaseModel):
    diagonal:list[str]=Field(min_length=1,max_length=12)
    linear:list[str]=Field(min_length=1,max_length=12)
    lower:list[str]=Field(min_length=1,max_length=12)
    upper:list[str]=Field(min_length=1,max_length=12)

class Uncertainty(BaseModel):
    model:Literal["sum","product","kinetic_energy"]
    a_low:str=Field(max_length=64)
    a_high:str=Field(max_length=64)
    b_low:str=Field(max_length=64)
    b_high:str=Field(max_length=64)
    samples:StrictInt=Field(default=4096,ge=128,le=20000)
    seed:StrictInt=Field(default=42,ge=0,lt=2**32)

def build_cosmos_router(current_user,limit):
    router=APIRouter(prefix="/v3/cosmos",tags=["cosmos"])
    @router.post("/linear-system")
    def solve(data:LinearSystem,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-linear")
        try:return system(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/quadratic-box")
    def optimize(data:QuadraticBox,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-optimize")
        try:return minimize_quadratic(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/uncertainty")
    def monte_carlo(data:Uncertainty,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-uncertainty")
        try:return uncertainty(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    return router
