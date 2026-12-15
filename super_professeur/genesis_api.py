from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .genesis_discovery import explore
from .genesis_simulation import simulate
from .genesis_hypotheses import hypotheses,experiments,relation
from .genesis_diffusion import solve as diffusion
from .genesis_theory import challenge
from typing import Literal
from pydantic import StrictInt

class Observation(BaseModel):
    x:str=Field(min_length=1,max_length=64)
    y:str=Field(min_length=1,max_length=64)

class Exploration(BaseModel):
    training:list[Observation]=Field(min_length=3,max_length=32)
    validation:list[Observation]=Field(min_length=2,max_length=32)
    tolerance:str=Field(default="0",max_length=64)

class Simulation(BaseModel):
    model:Literal["decay","oscillator","logistic"]
    rate:str=Field(min_length=1,max_length=64)
    initial:str=Field(min_length=1,max_length=64)
    duration:str=Field(min_length=1,max_length=64)
    steps:StrictInt=Field(default=128,ge=8,le=2048)
    method:Literal["euler","rk4"]="rk4"
    perturbation:str=Field(default="1/100",max_length=64)

class HypothesisInput(Exploration):
    families:list[str]|None=None
class ExperimentInput(Exploration):
    candidates:list[str]=Field(min_length=1,max_length=32)
    limit:StrictInt=Field(default=5,ge=1,le=5)
class RelationInput(BaseModel):
    sequence:list[str]=Field(min_length=4,max_length=24)
    check:list[str]=Field(min_length=2,max_length=8)
class DiffusionInput(BaseModel):
    diffusivity:str
    length:str
    duration:str
    cells:StrictInt=Field(default=32,ge=8,le=128)
    steps:StrictInt=Field(default=256,ge=8,le=4096)
    mode:StrictInt=Field(default=1,ge=1,le=4)
class TheoryInput(Exploration):
    independent_test:list[Observation]=Field(min_length=2,max_length=32)

def build_genesis_router(current_user,limit):
    router=APIRouter(prefix="/v3/genesis",tags=["genesis"])
    @router.post("/explore")
    def discover(data:Exploration,request:Request,user=Depends(current_user)):
        limit(request,"genesis-explore")
        try:
            return explore(**data.model_dump())
        except ValueError as exc:
            raise HTTPException(422,str(exc))
    @router.post("/simulate")
    def simulation(data:Simulation,request:Request,user=Depends(current_user)):
        limit(request,"genesis-simulation")
        try:
            return simulate(**data.model_dump())
        except ValueError as exc:
            raise HTTPException(422,str(exc))
    @router.post("/hypotheses")
    def generate(data:HypothesisInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-hypotheses")
        try:return hypotheses(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/experiments/design")
    def design(data:ExperimentInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-design")
        try:return experiments(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/relations")
    def relations(data:RelationInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-relations")
        try:return relation(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/diffusion")
    def heat(data:DiffusionInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-diffusion")
        try:return diffusion(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/theory/challenge")
    def test(data:TheoryInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-theory")
        try:return challenge(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    return router
