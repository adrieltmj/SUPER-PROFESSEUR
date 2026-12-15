from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field

class ProjectInput(BaseModel):
    kind:Literal["journey","circuit","measurement"]
class Response(BaseModel):
    response:str=Field(min_length=1,max_length=64)

def build_socratic_router(engine,current_user,limit):
    router=APIRouter(prefix="/v3/athena/projects",tags=["athena"])
    def checked(fn,*args):
        try:return fn(*args)
        except LookupError:raise HTTPException(404,"Project unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("",status_code=201)
    def start(data:ProjectInput,request:Request,user=Depends(current_user)):
        limit(request,"athena-project-start")
        return checked(engine.start,user["id"],data.kind)
    @router.get("/{ident}")
    def get(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"athena-project-get")
        return checked(engine.get,user["id"],ident)
    @router.post("/{ident}/hint")
    def hint(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"athena-project-hint")
        return checked(engine.hint,user["id"],ident)
    @router.post("/{ident}/answer")
    def answer(ident:str,data:Response,request:Request,user=Depends(current_user)):
        limit(request,"athena-project-answer")
        return checked(engine.answer,user["id"],ident,data.response)
    @router.delete("")
    def clear(request:Request,user=Depends(current_user)):
        limit(request,"athena-project-clear")
        return {"deleted":engine.clear(user["id"])}
    return router
