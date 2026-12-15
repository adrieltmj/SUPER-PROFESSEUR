from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .omega_workspace import spreadsheet

class DocumentInput(BaseModel):
    title:str=Field(min_length=1,max_length=100)
    kind:Literal["note","code","formula","table"]
    content:str=Field(max_length=8000)
class UpdateInput(DocumentInput):
    expected_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
class DeleteInput(BaseModel):
    expected_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
class SheetInput(BaseModel):
    grid:list[list[str]]=Field(min_length=1,max_length=20)

def build_workspace_router(workspace,current_user,limit):
    router=APIRouter(prefix="/v3/omega/workspace",tags=["omega-workspace"])
    @router.get("/projects")
    def listing(request:Request,user=Depends(current_user)):
        limit(request,"workspace-list");return workspace.list(user["id"])
    @router.post("/projects",status_code=201)
    def create(data:DocumentInput,request:Request,user=Depends(current_user)):
        limit(request,"workspace-create")
        try:return workspace.create(user["id"],**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/projects/{ident}")
    def get(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"workspace-get")
        try:return workspace.get(user["id"],ident)
        except LookupError:raise HTTPException(404,"Project unavailable")
    @router.put("/projects/{ident}")
    def update(ident:str,data:UpdateInput,request:Request,user=Depends(current_user)):
        limit(request,"workspace-update")
        try:return workspace.update(user["id"],ident,**data.model_dump())
        except LookupError:raise HTTPException(404,"Project unavailable")
        except ValueError as exc:raise HTTPException(409,str(exc))
    @router.post("/projects/{ident}/delete")
    def delete(ident:str,data:DeleteInput,request:Request,user=Depends(current_user)):
        limit(request,"workspace-delete")
        try:return workspace.delete(user["id"],ident,data.expected_sha256)
        except LookupError:raise HTTPException(404,"Project unavailable")
        except ValueError as exc:raise HTTPException(409,str(exc))
    @router.post("/spreadsheet")
    def sheet(data:SheetInput,request:Request,user=Depends(current_user)):
        limit(request,"workspace-spreadsheet")
        try:return spreadsheet(data.grid)
        except ValueError as exc:raise HTTPException(422,str(exc))
    return router
