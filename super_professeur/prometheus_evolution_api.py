from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Query,Request
from pydantic import BaseModel,Field,StrictBool,StrictInt
from .prometheus_evolution import conflicts,teaching_candidate
from .prometheus_freshness import transmission
from .prometheus_media import table,annotation

class Bookmark(BaseModel):
    doi:str=Field(min_length=7,max_length=320)
    start:StrictInt=Field(ge=0,le=20000)
    end:StrictInt=Field(ge=1,le=20000)
    label:str=Field(min_length=1,max_length=120)
class TableInput(BaseModel):
    text:str=Field(min_length=1,max_length=12000)
class Annotation(BaseModel):
    kind:Literal["image_description","audio_transcript","video_transcript"]
    asset_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
    text:str=Field(min_length=1,max_length=12000)
    rights_confirmed:StrictBool

class WatchInput(BaseModel):
    doi:str=Field(min_length=7,max_length=320)
    days:StrictInt=Field(default=30,ge=1,le=365)
class RefreshInput(BaseModel):
    doi:str=Field(min_length=7,max_length=320)
    expected_watch_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
    expected_document_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")

def build_evolution_router(documents,memory,review,current_user,limit,*,freshness=None):
    router=APIRouter(prefix="/v3/research/evolution",tags=["prometheus-evolution"])
    @router.get("/conflicts")
    def conflict(request:Request,count:int=Query(20,alias="limit",ge=1,le=40),user=Depends(current_user)):
        limit(request,"evolution-conflicts")
        return conflicts(documents,user["id"],count)
    @router.post("/memory",status_code=201)
    def remember(data:Bookmark,request:Request,user=Depends(current_user)):
        limit(request,"evolution-memory")
        try:return memory.remember(user["id"],**data.model_dump())
        except LookupError:raise HTTPException(404,"Document unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/memory")
    def recall(request:Request,user=Depends(current_user)):
        limit(request,"evolution-recall")
        return {"items":memory.list(user["id"])}
    @router.delete("/memory/{ident}")
    def remove(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"evolution-memory")
        if not memory.delete(user["id"],ident):raise HTTPException(404,"Bookmark unavailable")
        return {"deleted":True}
    @router.post("/table")
    def csv_table(data:TableInput,request:Request,user=Depends(current_user)):
        limit(request,"evolution-table")
        try:return table(data.text)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/annotation")
    def media(data:Annotation,request:Request,user=Depends(current_user)):
        limit(request,"evolution-annotation")
        try:return annotation(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/teaching/{ident}")
    def teaching(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"evolution-teaching")
        try:return teaching_candidate(review,user["id"],ident)
        except LookupError:raise HTTPException(404,"Review unavailable")
    @router.get("/transmission/{ident}")
    def gate(ident:str,request:Request,user=Depends(current_user)):
        limit(request,"evolution-transmission")
        try:return transmission(review,user["id"],ident)
        except LookupError:raise HTTPException(404,"Review unavailable")
    if freshness is not None:
        @router.post("/watch",status_code=201)
        def track(data:WatchInput,request:Request,user=Depends(current_user)):
            limit(request,"evolution-watch")
            try:return freshness.track(user["id"],**data.model_dump())
            except LookupError:raise HTTPException(404,"Document unavailable")
            except ValueError as exc:raise HTTPException(422,str(exc))
        @router.get("/watch")
        def watches(request:Request,user=Depends(current_user)):
            limit(request,"evolution-watch-list")
            return freshness.status(user["id"])
        @router.post("/watch/refresh")
        def refresh_watch(data:RefreshInput,request:Request,user=Depends(current_user)):
            limit(request,"evolution-watch")
            try:return freshness.refresh(user["id"],**data.model_dump())
            except LookupError:raise HTTPException(404,"Watch or document unavailable")
            except ValueError as exc:raise HTTPException(409,str(exc))
        @router.delete("/watch")
        def delete_watch(request:Request,doi:str=Query(min_length=7,max_length=320),user=Depends(current_user)):
            limit(request,"evolution-watch")
            if not freshness.delete(user["id"],doi):raise HTTPException(404,"Watch unavailable")
            return {"deleted":True}
    return router
