from typing import Literal,Any
from fastapi import APIRouter,Depends,HTTPException,Query,Request
from pydantic import BaseModel,Field,StrictBool
from .prometheus_publications import sections,citations
from .prometheus_autonomous import packet,verify_packet
from .prometheus_reading import dossier,measurements,compare as compare_measurements

class DocumentInput(BaseModel):
    doi:str=Field(min_length=7,max_length=320)
    title:str=Field(min_length=1,max_length=500)
    text:str=Field(min_length=1,max_length=20000)
    license:Literal["CC0-1.0","CC-BY-4.0","CC-BY-SA-4.0","operator-owned"]
    attribution:str=Field(min_length=1,max_length=500)
    rights_confirmed:StrictBool

class ReadingPacket(BaseModel):
    dois:list[str]=Field(min_length=2,max_length=6)
    query:str=Field(min_length=1,max_length=300)
    limit:int=Field(default=12,ge=2,le=20)
class PacketCheck(BaseModel):
    report:dict[str,Any]

def build_documents_router(documents,current_user,limit):
    router=APIRouter(prefix="/v3/research/documents",tags=["prometheus-v3"])
    @router.post("",status_code=201)
    def put(data:DocumentInput,request:Request,user=Depends(current_user)):
        limit(request,"research-documents-write")
        try:
            return documents.put(user["id"],**data.model_dump())
        except ValueError as exc:
            raise HTTPException(422,str(exc))
    @router.get("/search")
    def search(request:Request,q:str=Query(min_length=1,max_length=300),count:int=Query(10,alias="limit",ge=1,le=20),user=Depends(current_user)):
        limit(request,"research-documents-search")
        return {"results":documents.search(user["id"],q,count),"scope":"private_user_supplied_text","scientific_claim_verified":False}
    @router.get("/vector-search")
    def vector_search(request:Request,q:str=Query(min_length=1,max_length=300),count:int=Query(10,alias="limit",ge=1,le=20),user=Depends(current_user)):
        limit(request,"research-documents-vector-search")
        return {"results":documents.vector_search(user["id"],q,count),"scope":"private_sparse_lexical_vectors","scientific_claim_verified":False}
    @router.get("/compare")
    def compare(request:Request,left:str=Query(min_length=7,max_length=320),right:str=Query(min_length=7,max_length=320),user=Depends(current_user)):
        limit(request,"research-documents-compare")
        try:
            return documents.compare(user["id"],left,right)
        except LookupError:
            raise HTTPException(404,"Document unavailable")
        except ValueError as exc:
            raise HTTPException(422,str(exc))
    @router.get("/graph")
    def graph(request:Request,q:str | None=Query(None,min_length=1,max_length=300),count:int=Query(30,alias="limit",ge=1,le=60),user=Depends(current_user)):
        limit(request,"research-documents-graph")
        return documents.graph(user["id"],q,count)
    @router.get("/conflicts")
    def conflicts(request:Request,count:int=Query(20,alias="limit",ge=1,le=40),user=Depends(current_user)):
        limit(request,"research-documents-conflicts")
        return documents.conflicts(user["id"],count)
    @router.get("/analyze")
    def analyze(request:Request,doi:str=Query(min_length=7,max_length=320),user=Depends(current_user)):
        limit(request,"research-documents-analyze")
        try:
            return documents.analyze(user["id"],doi)
        except LookupError:
            raise HTTPException(404,"Document unavailable")
    @router.delete("")
    def delete(request:Request,doi:str=Query(min_length=7,max_length=320),user=Depends(current_user)):
        limit(request,"research-documents-write")
        if not documents.delete(user["id"],doi):
            raise HTTPException(404,"Document unavailable")
        return {"deleted":True}
    @router.get("/sections")
    def structured(request:Request,doi:str=Query(min_length=7,max_length=320),user=Depends(current_user)):
        limit(request,"research-sections")
        try:return sections(documents,user["id"],doi)
        except LookupError:raise HTTPException(404,"Document unavailable")
    @router.get("/citation-graph")
    def citation_graph(request:Request,count:int=Query(60,alias="limit",ge=1,le=100),user=Depends(current_user)):
        limit(request,"research-citations")
        return citations(documents,user["id"],count)
    @router.get("/reading")
    def read_dossier(request:Request,doi:str=Query(min_length=7,max_length=320),q:str=Query(min_length=1,max_length=300),count:int=Query(12,alias="limit",ge=1,le=20),user=Depends(current_user)):
        limit(request,"research-reading")
        try:return dossier(documents,user["id"],doi,q,count)
        except LookupError:raise HTTPException(404,"Document unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/measurements")
    def read_measurements(request:Request,doi:str=Query(min_length=7,max_length=320),user=Depends(current_user)):
        limit(request,"research-measurements")
        try:return measurements(documents,user["id"],doi)
        except LookupError:raise HTTPException(404,"Document unavailable")
    @router.get("/measurement-compare")
    def compare_values(request:Request,left:str=Query(min_length=7,max_length=320),right:str=Query(min_length=7,max_length=320),left_start:int=Query(ge=0,le=20000),right_start:int=Query(ge=0,le=20000),user=Depends(current_user)):
        limit(request,"research-measurement-compare")
        try:return compare_measurements(documents,user["id"],left,right,left_start,right_start)
        except LookupError:raise HTTPException(404,"Measurement unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/review-packet")
    def review_packet(data:ReadingPacket,request:Request,user=Depends(current_user)):
        limit(request,"research-review-packet")
        try:return packet(documents,user["id"],**data.model_dump())
        except LookupError:raise HTTPException(404,"Document unavailable")
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/review-packet/check")
    def packet_check(data:PacketCheck,request:Request,user=Depends(current_user)):
        limit(request,"research-review-packet-check")
        try:return verify_packet(documents,user["id"],data.report)
        except (ValueError,TypeError,RecursionError):raise HTTPException(422,"Invalid review packet")
    return router
