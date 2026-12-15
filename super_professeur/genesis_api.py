from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .genesis_discovery import explore
from .genesis_creator import hypotheses as factorial_hypotheses,register as factorial_register,compare as factorial_compare,reproduce as factorial_reproduce,enclosure
from .genesis_compact import compact_register,compact_compare,compact_reproduce
from .genesis_design import design as layer_design,register as layer_register,compare as layer_compare,reproduction as layer_reproduction
from .genesis_invention import recurrence,counterexample
from .genesis_cooling import compare as cooling_compare
from .genesis_simulation import simulate
from .genesis_hypotheses import hypotheses,experiments,relation
from .genesis_diffusion import solve as diffusion
from .genesis_theory import challenge
from .genesis_replication import register,compare,optimize,reproduce,independent_check
from .genesis_engineering import insulation
from typing import Literal,Any
from pydantic import StrictInt

class Observation(BaseModel):
    x:str=Field(min_length=1,max_length=64)
    y:str=Field(min_length=1,max_length=64)

class Exploration(BaseModel):
    training:list[Observation]=Field(min_length=3,max_length=32)
    validation:list[Observation]=Field(min_length=2,max_length=32)
    tolerance:str=Field(default="0",max_length=64)

class Simulation(BaseModel):
    model:Literal["decay","oscillator","logistic"]
    rate:str=Field(min_length=1,max_length=64)
    initial:str=Field(min_length=1,max_length=64)
    duration:str=Field(min_length=1,max_length=64)
    steps:StrictInt=Field(default=128,ge=8,le=2048)
    method:Literal["euler","rk4"]="rk4"
    perturbation:str=Field(default="1/100",max_length=64)

class HypothesisInput(Exploration):
    families:list[str]|None=None
class ExperimentInput(Exploration):
    candidates:list[str]=Field(min_length=1,max_length=32)
    limit:StrictInt=Field(default=5,ge=1,le=5)
class RelationInput(BaseModel):
    sequence:list[str]=Field(min_length=4,max_length=24)
    check:list[str]=Field(min_length=2,max_length=8)
class DiffusionInput(BaseModel):
    diffusivity:str
    length:str
    duration:str
    cells:StrictInt=Field(default=32,ge=8,le=128)
    steps:StrictInt=Field(default=256,ge=8,le=4096)
    mode:StrictInt=Field(default=1,ge=1,le=4)
class TheoryInput(Exploration):
    independent_test:list[Observation]=Field(min_length=2,max_length=32)

class Registration(Exploration):
    test_x:list[str]=Field(min_length=2,max_length=16)
class Registered(BaseModel):
    registration:dict[str,Any]
class CompareRegistered(Registered):
    observations:list[Observation]=Field(min_length=2,max_length=16)
class OptimizeRegistered(Registered):
    costs:list[str]=Field(min_length=2,max_length=16)
    budget:str
    max_measurements:StrictInt=Field(default=4,ge=1,le=4)
class ReproduceRegistered(Registered):
    report:dict[str,Any]
class IndependentRegistered(CompareRegistered):
    external_predictions:dict[str,list[str]]
    declared_reviewer:str=Field(min_length=1,max_length=120)
class InsulationInput(BaseModel):
    area:str
    temperature_difference:str
    max_heat_loss:str
    max_cost:str
    candidates:list[dict[str,str]]=Field(min_length=1,max_length=24)

class RecurrenceInput(BaseModel):
    training:list[str]=Field(min_length=4,max_length=16)
    validation:list[str]=Field(min_length=2,max_length=8)
class CounterexampleInput(BaseModel):
    sample_x:list[str]=Field(min_length=2,max_length=8)
    coefficients:list[str]=Field(min_length=1,max_length=9)
    test_x:str
    scale:str="1"
class CoolingObservation(BaseModel):
    step:StrictInt=Field(ge=0,le=32)
    temperature:str
class CoolingInput(BaseModel):
    training:list[CoolingObservation]=Field(min_length=3,max_length=16)
    validation:list[CoolingObservation]=Field(min_length=2,max_length=16)
    ambient:str
    rates:list[str]=Field(min_length=1,max_length=24)
    candidates:list[StrictInt]=Field(min_length=1,max_length=16)
    tolerance:str="0"

class LayerDesign(BaseModel):
    area:str
    delta_t:str
    max_heat:str
    max_thickness:str
    max_cost:str
    materials:list[dict[str,str]]=Field(min_length=1,max_length=12)
class LayerRegistration(BaseModel):
    design_report:dict[str,Any]
    temperature_differences:list[str]=Field(min_length=2,max_length=12)
    tolerance:str="0"
class LayerComparison(BaseModel):
    registration:dict[str,Any]
    observations:list[dict[str,str]]=Field(min_length=2,max_length=12)
class LayerReproduction(BaseModel):
    registration:dict[str,Any]
    report:dict[str,Any]
    external_predictions:list[str]=Field(min_length=2,max_length=12)
    reviewer:str=Field(min_length=1,max_length=120)

class CompactRegistration(BaseModel):
    inputs:LayerDesign
    design_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
    temperature_differences:list[str]=Field(min_length=2,max_length=12)
    tolerance:str="0"
class CompactReproduction(LayerComparison):
    comparison_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
    external_predictions:list[str]=Field(min_length=2,max_length=12)
    reviewer:str=Field(min_length=1,max_length=120)

class FactorialInput(BaseModel):
    training:list[dict[str,str]]=Field(min_length=4,max_length=4)
    validation:list[dict[str,str]]=Field(min_length=2,max_length=12)
    tolerance:str="0"
class FactorialRegistration(FactorialInput):
    test_points:list[dict[str,str]]=Field(min_length=2,max_length=12)
class FactorialComparison(BaseModel):
    registration:dict[str,Any]
    measured:list[dict[str,str]]=Field(min_length=2,max_length=12)
class FactorialReproduction(FactorialComparison):
    expected_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
class EnclosureInput(BaseModel):
    dimensions:list[str]=Field(min_length=1,max_length=12)
    min_volume:str
    max_dimension:str
    material_cost_per_m2:str
    surface_budget:str
    cost_budget:str

def build_genesis_router(current_user,limit):
    router=APIRouter(prefix="/v3/genesis",tags=["genesis"])
    @router.post("/explore")
    def discover(data:Exploration,request:Request,user=Depends(current_user)):
        limit(request,"genesis-explore")
        try:
            return explore(**data.model_dump())
        except ValueError as exc:
            raise HTTPException(422,str(exc))
    @router.post("/simulate")
    def simulation(data:Simulation,request:Request,user=Depends(current_user)):
        limit(request,"genesis-simulation")
        try:
            return simulate(**data.model_dump())
        except ValueError as exc:
            raise HTTPException(422,str(exc))
    @router.post("/hypotheses")
    def generate(data:HypothesisInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-hypotheses")
        try:return hypotheses(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/experiments/design")
    def design(data:ExperimentInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-design")
        try:return experiments(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/relations")
    def relations(data:RelationInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-relations")
        try:return relation(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/diffusion")
    def heat(data:DiffusionInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-diffusion")
        try:return diffusion(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/theory/challenge")
    def test(data:TheoryInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-theory")
        try:return challenge(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/preregister")
    def preregister(data:Registration,request:Request,user=Depends(current_user)):
        limit(request,"genesis-preregister")
        try:return register(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/preregister/compare")
    def compare_registered(data:CompareRegistered,request:Request,user=Depends(current_user)):
        limit(request,"genesis-compare")
        try:return compare(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/preregister/optimize")
    def optimize_registered(data:OptimizeRegistered,request:Request,user=Depends(current_user)):
        limit(request,"genesis-optimize")
        try:return optimize(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/engineering/insulation")
    def design_insulation(data:InsulationInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-insulation")
        try:return insulation(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/preregister/reproduce")
    def reproduce_registered(data:ReproduceRegistered,request:Request,user=Depends(current_user)):
        limit(request,"genesis-reproduce")
        try:return reproduce(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/preregister/independent-check")
    def check_independent(data:IndependentRegistered,request:Request,user=Depends(current_user)):
        limit(request,"genesis-independent-check")
        try:return independent_check(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/invention/recurrence")
    def recurrence_route(data:RecurrenceInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-recurrence")
        try:return recurrence(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/invention/counterexample")
    def counterexample_route(data:CounterexampleInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-counterexample")
        try:return counterexample(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/invention/cooling")
    def cooling_route(data:CoolingInput,request:Request,user=Depends(current_user)):
        limit(request,"genesis-cooling")
        try:return cooling_compare(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/invention/layers")
    def layers(data:LayerDesign,request:Request,user=Depends(current_user)):
        limit(request,"genesis-layer-design")
        try:return layer_design(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/invention/layers/register")
    def register_layers(data:LayerRegistration,request:Request,user=Depends(current_user)):
        limit(request,"genesis-layer-register")
        try:return layer_register(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/invention/layers/compare")
    def compare_layers(data:LayerComparison,request:Request,user=Depends(current_user)):
        limit(request,"genesis-layer-compare")
        try:return layer_compare(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/invention/layers/reproduce")
    def reproduce_layers(data:LayerReproduction,request:Request,user=Depends(current_user)):
        limit(request,"genesis-layer-reproduce")
        try:return layer_reproduction(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/invention/layers/compact/register")
    def compact_registration(data:CompactRegistration,request:Request,user=Depends(current_user)):
        limit(request,"genesis-compact-register")
        try:return compact_register(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/invention/layers/compact/compare")
    def compact_comparison(data:LayerComparison,request:Request,user=Depends(current_user)):
        limit(request,"genesis-compact-compare")
        try:return compact_compare(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/invention/layers/compact/reproduce")
    def compact_reproduction(data:CompactReproduction,request:Request,user=Depends(current_user)):
        limit(request,"genesis-compact-reproduce")
        try:return compact_reproduce(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/creator/factorial")
    def creator_factorial(data:FactorialInput,request:Request,user=Depends(current_user)):
        limit(request,"creator-factorial")
        try:return factorial_hypotheses(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/creator/register")
    def creator_register(data:FactorialRegistration,request:Request,user=Depends(current_user)):
        limit(request,"creator-register")
        try:return factorial_register(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/creator/compare")
    def creator_compare(data:FactorialComparison,request:Request,user=Depends(current_user)):
        limit(request,"creator-compare")
        try:return factorial_compare(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/creator/reproduce")
    def creator_reproduce(data:FactorialReproduction,request:Request,user=Depends(current_user)):
        limit(request,"creator-reproduce")
        try:return factorial_reproduce(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/creator/enclosure")
    def creator_enclosure(data:EnclosureInput,request:Request,user=Depends(current_user)):
        limit(request,"creator-enclosure")
        try:return enclosure(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    return router
