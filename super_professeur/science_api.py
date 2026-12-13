from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Query,Request
from pydantic import BaseModel,Field
from .science import PROTOCOLS
from .genesis_discovery import discover
from .genesis_dimensions import discover_dimensioned

class Experiment(BaseModel):
    protocol: Literal["constant-acceleration-v1","kinetic-energy-v1","ohm-law-v1","pendulum-small-angle-squared-v1"]
    inputs: dict[str,str]

class Proposal(BaseModel):
    question: str=Field(min_length=3,max_length=300)
    method: str=Field(min_length=3,max_length=2000)
    experiment_id: str | None=Field(default=None,max_length=80)

class Observation(BaseModel):
    x: list[str]=Field(min_length=1,max_length=2)
    y: str=Field(max_length=64)

class Discovery(BaseModel):
    variables: int=Field(ge=1,le=2,strict=True)
    degree: int=Field(ge=1,le=3,strict=True)
    max_terms: int=Field(ge=1,le=3,strict=True)
    tolerance: str=Field(max_length=64)
    observations: dict[Literal["train","validation","test"],list[Observation]]

class DimensionedDiscovery(BaseModel):
    experiment: Discovery
    input_units: list[str]=Field(min_length=1,max_length=2)
    output_unit: str=Field(max_length=16)
    coefficient_units: list[str]=Field(min_length=1,max_length=12)

def build_science_router(science,current_user,limit):
    router=APIRouter(prefix="/v1/science",tags=["scientific-core"])

    @router.post("/discovery")
    def discovery(data: Discovery,request: Request,user=Depends(current_user)):
        limit(request,"science-discovery")
        try:return discover(data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))

    @router.post("/discovery/dimensions")
    def dimensioned_discovery(data: DimensionedDiscovery,request: Request,user=Depends(current_user)):
        limit(request,"science-discovery")
        try:return discover_dimensioned(data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))

    @router.get("/publications")
    def publications(q: str=Query(min_length=2,max_length=300),user=Depends(current_user)):
        return {"results":science.search(q),"scope":"local_crossref_metadata","full_text_analyzed":False}

    @router.get("/protocols")
    def protocols(user=Depends(current_user)):
        return {"protocols":PROTOCOLS,"scope":"deterministic_mathematical_models"}

    @router.post("/experiments",status_code=201)
    def experiment(data: Experiment,request: Request,user=Depends(current_user)):
        limit(request,"science-experiment")
        try: return science.run(user["id"],data.protocol,data.inputs)
        except ValueError as exc: raise HTTPException(422,str(exc))

    @router.get("/experiments/{ident}")
    def get(ident: str,user=Depends(current_user)):
        try: return science.get(user["id"],ident)
        except LookupError: raise HTTPException(404,"Experiment unavailable")

    @router.post("/experiments/{ident}/reproduce")
    def reproduce(ident: str,request: Request,user=Depends(current_user)):
        limit(request,"science-reproduce")
        try: return science.reproduce(user["id"],ident)
        except LookupError: raise HTTPException(404,"Experiment unavailable")

    @router.post("/proposals",status_code=201)
    def propose(data: Proposal,request: Request,user=Depends(current_user)):
        limit(request,"science-propose")
        try: return science.propose(user["id"],data.question,data.method,data.experiment_id)
        except LookupError: raise HTTPException(404,"Experiment unavailable")
        except ValueError as exc: raise HTTPException(422,str(exc))

    @router.get("/proposals")
    def proposals(user=Depends(current_user)):
        return {"results":science.proposals(user["id"]),"scope":"unverified_hypotheses"}

    return router
