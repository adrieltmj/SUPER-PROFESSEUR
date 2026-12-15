from typing import Literal
from fastapi import APIRouter,Depends,Request,Query,HTTPException
from .alexandria_foundations import manifest,search
from .alexandria_grand import manifest as grand_manifest,search as grand_search,reading_path
from .alexandria_extension import catalog,search as catalog_search

def build_alexandria_router(current_user,limit):
    router=APIRouter(prefix="/v3/alexandria",tags=["alexandria"])
    @router.get("/manifest")
    def summary(request:Request,user=Depends(current_user)):
        limit(request,"alexandria-manifest")
        return manifest()
    @router.get("/notes")
    def query(request:Request,q:str=Query(min_length=1,max_length=300),domain:Literal["mathématiques","physique","chimie","biologie","informatique"]|None=None,count:int=Query(10,alias="limit",ge=1,le=20),user=Depends(current_user)):
        limit(request,"alexandria-notes")
        return search(q,domain,count)
    @router.get("/catalog/manifest")
    def full_catalog(request:Request,user=Depends(current_user)):
        limit(request,"alexandria-catalog-manifest")
        return catalog()
    @router.get("/catalog/notes")
    def full_query(request:Request,q:str=Query(min_length=1,max_length=300),domain:Literal["mathématiques","physique","chimie","biologie","informatique","industrie","sciences humaines et économie","savoir-faire"]|None=None,count:int=Query(10,alias="limit",ge=1,le=20),user=Depends(current_user)):
        limit(request,"alexandria-catalog-notes")
        return catalog_search(q,domain,count)
    @router.get("/grand/manifest")
    def grand_summary(request:Request,user=Depends(current_user)):
        limit(request,"alexandria-grand-manifest")
        return grand_manifest()
    @router.get("/grand/notes")
    def grand_query(request:Request,q:str=Query(min_length=1,max_length=300),domain:str|None=None,count:int=Query(10,alias="limit",ge=1,le=20),user=Depends(current_user)):
        limit(request,"alexandria-grand-notes")
        try:return grand_search(q,domain,count)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/grand/path/{ident}")
    def grand_path(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"alexandria-grand-path")
        try:return reading_path(ident)
        except LookupError:raise HTTPException(404,"Note unavailable")
    return router
