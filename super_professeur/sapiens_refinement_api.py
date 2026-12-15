from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field,StrictBool
from .logos_deduction import deduce

class Deduction(BaseModel):
    model:Literal["uniform_motion","ideal_dc_resistor","solution_molarity"]
    facts:dict[str,str]=Field(min_length=1,max_length=6)
    goal:str=Field(min_length=1,max_length=32)
class Remember(Deduction):
    confirmed:StrictBool=False

def build_refinement_router(memory,current_user,limit):
    router=APIRouter(prefix="/v3/sapiens/refinement",tags=["sapiens-refinement"])
    @router.post("/deduce")
    def solve(data:Deduction,request:Request,user=Depends(current_user)):
        limit(request,"refinement-deduce")
        try:return deduce(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/memory",status_code=201)
    def save(data:Remember,request:Request,user=Depends(current_user)):
        limit(request,"refinement-memory-save")
        try:return memory.save(user["id"],**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/memory")
    def listing(request:Request,user=Depends(current_user)):
        limit(request,"refinement-memory-list");return memory.list(user["id"])
    @router.get("/memory/{ident}")
    def get(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"refinement-memory-get")
        try:return memory.get(user["id"],ident)
        except LookupError:raise HTTPException(404,"Memory unavailable")
    @router.delete("/memory/{ident}")
    def delete(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"refinement-memory-delete")
        try:return memory.delete(user["id"],ident)
        except LookupError:raise HTTPException(404,"Memory unavailable")
    return router
