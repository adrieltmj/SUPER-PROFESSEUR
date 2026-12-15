from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field,StrictInt

class Evidence(BaseModel):
    doi:str=Field(min_length=7,max_length=320)
    document_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
    start:StrictInt=Field(ge=0,le=20000)
    end:StrictInt=Field(ge=1,le=20000)
    role:Literal["supports","challenges","context"]

class ReviewInput(BaseModel):
    claim:str=Field(min_length=1,max_length=1000)
    references:list[Evidence]=Field(min_length=1,max_length=6)

class Decision(BaseModel):
    decision:Literal["insufficient_evidence","supported_candidate","contested_candidate","rejected_candidate"]
    rationale:str=Field(min_length=1,max_length=1500)

def build_review_router(review,current_user,limit):
    router=APIRouter(prefix="/v3/veritas/reviews",tags=["veritas"])
    @router.post("",status_code=201)
    def create(data:ReviewInput,request:Request,user=Depends(current_user)):
        limit(request,"veritas-write")
        try:
            return review.create(user["id"],data.claim,[r.model_dump() for r in data.references])
        except LookupError:
            raise HTTPException(404,"Evidence unavailable")
        except ValueError as exc:
            raise HTTPException(422,str(exc))
    @router.get("")
    def listing(request:Request,user=Depends(current_user)):
        limit(request,"veritas-read")
        return {"results":review.list(user["id"])}
    @router.get("/{ident}")
    def get(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"veritas-read")
        try:
            return review.get(user["id"],ident)
        except LookupError:
            raise HTTPException(404,"Review unavailable")
    @router.post("/{ident}/decisions",status_code=201)
    def decide(ident:str,data:Decision,request:Request,user=Depends(current_user)):
        limit(request,"veritas-write")
        try:
            return review.decide(user["id"],ident,**data.model_dump())
        except LookupError:
            raise HTTPException(404,"Review unavailable")
        except ValueError as exc:
            raise HTTPException(422,str(exc))
    @router.delete("/{ident}")
    def delete(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"veritas-write")
        if not review.delete(user["id"],ident):
            raise HTTPException(404,"Review unavailable")
        return {"deleted":True}
    return router
