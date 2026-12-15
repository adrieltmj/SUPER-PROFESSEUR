from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .genesis_discovery import explore

class Observation(BaseModel):
    x:str=Field(min_length=1,max_length=64)
    y:str=Field(min_length=1,max_length=64)

class Exploration(BaseModel):
    training:list[Observation]=Field(min_length=3,max_length=32)
    validation:list[Observation]=Field(min_length=2,max_length=32)
    tolerance:str=Field(default="0",max_length=64)

def build_genesis_router(current_user,limit):
    router=APIRouter(prefix="/v3/genesis",tags=["genesis"])
    @router.post("/explore")
    def discover(data:Exploration,request:Request,user=Depends(current_user)):
        limit(request,"genesis-explore")
        try:
            return explore(**data.model_dump())
        except ValueError as exc:
            raise HTTPException(422,str(exc))
    return router
