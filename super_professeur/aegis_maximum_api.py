from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field,StrictInt

class Note(BaseModel):
    title:str=Field(min_length=1,max_length=100)
    text:str=Field(min_length=1,max_length=8000)
class Update(Note):
    expected_revision:StrictInt=Field(ge=1)
class Delete(BaseModel):
    expected_revision:StrictInt=Field(ge=1)
class PasswordChange(BaseModel):
    current_password:str=Field(min_length=12,max_length=128)
    new_password:str=Field(min_length=12,max_length=128)

def build_maximum_router(vault,auth,current_user,token,limit):
    from .auth import AuthError
    router=APIRouter(prefix="/v3/aegis",tags=["aegis-maximum"])
    def call(fn,*args,**kw):
        if vault.cipher is None:raise HTTPException(503,"Encrypted vault not configured")
        try:return fn(*args,**kw)
        except LookupError:raise HTTPException(404,"Note unavailable")
        except ValueError:raise HTTPException(422,"Invalid note or revision conflict")
        except RuntimeError:raise HTTPException(409,"Encrypted note unavailable or key mismatch")
    @router.get("/vault/status")
    def status(request:Request,user=Depends(current_user)):
        limit(request,"aegis-vault-status")
        return {"configured":vault.cipher is not None,"algorithm":"AES-256-GCM","whole_database_encrypted":False,
                "server_key_accessible_to_operator":True,"end_to_end_encrypted":False,"automatic_migration":False}
    @router.get("/vault")
    def listing(request:Request,user=Depends(current_user)):
        limit(request,"aegis-vault-list");return call(vault.list,user["id"])
    @router.post("/vault",status_code=201)
    def create(data:Note,request:Request,user=Depends(current_user)):
        limit(request,"aegis-vault-create");return call(vault.create,user["id"],**data.model_dump())
    @router.get("/vault/{ident}")
    def get(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"aegis-vault-get");return call(vault.get,user["id"],ident)
    @router.put("/vault/{ident}")
    def update(ident:str,data:Update,request:Request,user=Depends(current_user)):
        limit(request,"aegis-vault-update");return call(vault.update,user["id"],ident,**data.model_dump())
    @router.post("/vault/{ident}/delete")
    def delete(ident:str,data:Delete,request:Request,user=Depends(current_user)):
        limit(request,"aegis-vault-delete");return call(vault.delete,user["id"],ident,data.expected_revision)
    @router.post("/password/change")
    def change(data:PasswordChange,request:Request,user=Depends(current_user),value=Depends(token)):
        limit(request,"aegis-password-change")
        try:return auth.change_password(user["id"],value,**data.model_dump())
        except AuthError:raise HTTPException(401,"Password change rejected")
    @router.post("/sessions/revoke-all")
    def revoke(request:Request,user=Depends(current_user),value=Depends(token)):
        limit(request,"aegis-revoke-all")
        try:return auth.revoke_all(user["id"],value)
        except AuthError:raise HTTPException(401,"Invalid session")
    return router
