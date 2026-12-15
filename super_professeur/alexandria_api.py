from typing import Literal
from fastapi import APIRouter,Depends,Request,Query
from .alexandria_foundations import manifest,search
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
    return router
