from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field,StrictInt
from .cosmos_compute import system,minimize_quadratic,uncertainty
from .cosmos_extreme import polynomial_product,kinetics,stepped_prism
from .cosmos_cad import tube
from .cosmos_thermoelastic import compare as thermoelastic_compare
from .cosmos_reference import qualify
from .cosmos_professional import taylor,conjugate_gradient,mech_thermal,rc_step,stoichiometry
from .cosmos_sparse import solve as sparse_solve
from .cosmos_calculus import interpolate,calculus
from .cosmos_laboratory import damped_oscillator,thermal,resistor_network
from .cosmos_chemistry import composition
from .cosmos_design import drawing,solid,mesh
from .cosmos_multiphysics import expansion

class LinearSystem(BaseModel):
    matrix:list[list[str]]=Field(min_length=1,max_length=12)
    vector:list[str]=Field(min_length=1,max_length=12)

class QuadraticBox(BaseModel):
    diagonal:list[str]=Field(min_length=1,max_length=12)
    linear:list[str]=Field(min_length=1,max_length=12)
    lower:list[str]=Field(min_length=1,max_length=12)
    upper:list[str]=Field(min_length=1,max_length=12)

class Uncertainty(BaseModel):
    model:Literal["sum","product","kinetic_energy"]
    a_low:str=Field(max_length=64)
    a_high:str=Field(max_length=64)
    b_low:str=Field(max_length=64)
    b_high:str=Field(max_length=64)
    samples:StrictInt=Field(default=4096,ge=128,le=20000)
    seed:StrictInt=Field(default=42,ge=0,lt=2**32)

class Tridiagonal(BaseModel):
    lower:list[str]=Field(max_length=4095)
    diagonal:list[str]=Field(min_length=2,max_length=4096)
    upper:list[str]=Field(max_length=4095)
    vector:list[str]=Field(min_length=2,max_length=4096)
class Interpolation(BaseModel):
    samples:list[dict[str,str]]=Field(min_length=2,max_length=9)
class Calculus(BaseModel):
    coefficients:list[str]=Field(min_length=1,max_length=13)
    lower:str
    upper:str
    at:str
class Mechanical(BaseModel):
    mass:str
    spring:str
    damping:str
    position:str
    velocity:str
    duration:str
    steps:StrictInt=Field(default=256,ge=16,le=4096)
class Thermal(BaseModel):
    capacity:str
    conductance:str
    initial:str
    ambient:str
    duration:str
    steps:StrictInt=Field(default=128,ge=8,le=512)
class Branch(BaseModel):
    a:StrictInt
    b:StrictInt
    resistance:str
class FixedVoltage(BaseModel):
    node:StrictInt
    voltage:str
class Circuit(BaseModel):
    nodes:StrictInt=Field(ge=2,le=12)
    branches:list[Branch]=Field(min_length=1,max_length=32)
    fixed:list[FixedVoltage]=Field(min_length=1,max_length=12)

class Composition(BaseModel):
    components:list[dict[str,str]]=Field(min_length=2,max_length=16)
class Dimensions(BaseModel):
    length:str=Field(max_length=64)
    width:str=Field(max_length=64)
    height:str=Field(max_length=64)
class Solid(Dimensions):
    density:str=Field(max_length=64)
class Mesh(Dimensions):
    frames:StrictInt=Field(default=24,ge=2,le=120)
class Expansion(BaseModel):
    length_mm:str=Field(max_length=64)
    delta_temperature:str=Field(max_length=64)
    maximum_expansion_mm:str=Field(max_length=64)
    maximum_cost:str=Field(max_length=64)
    candidates:list[dict[str,str]]=Field(min_length=1,max_length=24)

class TaylorInput(BaseModel):
    coefficients:list[str]=Field(min_length=1,max_length=13)
    center:str
    at:str
    order:StrictInt=Field(ge=0,le=12)
class CGInput(BaseModel):
    diagonal:list[str]=Field(min_length=2,max_length=4096)
    off_diagonal:list[str]=Field(min_length=1,max_length=4095)
    vector:list[str]=Field(min_length=2,max_length=4096)
    tolerance:str="1/100000000"
    max_iterations:StrictInt=Field(default=512,ge=1,le=4096)
class MechThermalInput(Mechanical):
    heat_capacity:str
    initial_temperature:str
class RCInput(BaseModel):
    resistance:str
    capacitance:str
    source_voltage:str
    initial_voltage:str
    duration:str
    steps:StrictInt=Field(default=128,ge=8,le=512)
class Species(BaseModel):
    id:str
    atoms:dict[str,StrictInt]
    coefficient:str
    initial_mol:str
class StoichiometryInput(BaseModel):
    species:list[Species]=Field(min_length=2,max_length=12)

class TubeInput(Solid):
    wall:str=Field(max_length=64)
    frames:StrictInt=Field(default=24,ge=2,le=120)
class ThermoelasticInput(BaseModel):
    length_mm:str
    area_mm2:str
    delta_temperature:str
    max_stress_mpa:str
    max_cost:str
    candidates:list[dict[str,str]]=Field(min_length=1,max_length=24)

class ProductIntegral(BaseModel):
    left:list[str]=Field(min_length=1,max_length=9)
    right:list[str]=Field(min_length=1,max_length=9)
    lower:str
    upper:str
class KineticsInput(BaseModel):
    forward:str
    reverse:str
    initial_a:str
    initial_b:str
    duration:str
    steps:StrictInt=Field(default=128,ge=8,le=512)
class SteppedPrism(BaseModel):
    length:str
    height:str
    step_length:str
    step_height:str
    depth:str
    density:str
    frames:StrictInt=Field(default=24,ge=2,le=120)

def build_cosmos_router(current_user,limit):
    router=APIRouter(prefix="/v3/cosmos",tags=["cosmos"])
    @router.post("/linear-system")
    def solve(data:LinearSystem,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-linear")
        try:return system(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/quadratic-box")
    def optimize(data:QuadraticBox,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-optimize")
        try:return minimize_quadratic(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/uncertainty")
    def monte_carlo(data:Uncertainty,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-uncertainty")
        try:return uncertainty(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/tridiagonal")
    def tridiagonal(data:Tridiagonal,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-tridiagonal")
        try:return sparse_solve(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/interpolation")
    def interpolation(data:Interpolation,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-interpolation")
        try:return interpolate(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/calculus")
    def calculus_route(data:Calculus,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-calculus")
        try:return calculus(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/mechanics/damped-oscillator")
    def mechanics(data:Mechanical,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-mechanics")
        try:return damped_oscillator(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/thermal/relaxation")
    def heat(data:Thermal,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-thermal")
        try:return thermal(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/circuits/resistive")
    def circuit(data:Circuit,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-circuit")
        try:return resistor_network(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/chemistry/composition")
    def chemistry(data:Composition,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-composition")
        try:return composition(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/design/drawing")
    def orthographic(data:Dimensions,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-drawing")
        try:return drawing(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/design/solid")
    def parametric(data:Solid,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-solid")
        try:return solid(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/design/mesh")
    def geometry(data:Mesh,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-mesh")
        try:return mesh(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/multiphysics/expansion")
    def thermo_mechanics(data:Expansion,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-expansion")
        try:return expansion(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/symbolic/taylor")
    def taylor_route(data:TaylorInput,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-taylor")
        try:return taylor(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/numerical/cg")
    def cg_route(data:CGInput,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-cg")
        try:return conjugate_gradient(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/multiphysics/mech-thermal")
    def mech_thermal_route(data:MechThermalInput,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-mech-thermal")
        try:return mech_thermal(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/circuits/rc")
    def rc_route(data:RCInput,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-rc")
        try:return rc_step(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/chemistry/stoichiometry")
    def stoich_route(data:StoichiometryInput,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-stoichiometry")
        try:return stoichiometry(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/design/tube")
    def tube_route(data:TubeInput,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-tube")
        try:return tube(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/multiphysics/thermoelastic")
    def thermoelastic_route(data:ThermoelasticInput,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-thermoelastic")
        try:return thermoelastic_compare(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/qualification/reference")
    def reference_route(request:Request,user=Depends(current_user)):
        limit(request,"cosmos-reference")
        return qualify()
    @router.post("/extreme/product-integral")
    def product_integral(data:ProductIntegral,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-extreme-product")
        try:return polynomial_product(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/extreme/kinetics")
    def kinetics_route(data:KineticsInput,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-extreme-kinetics")
        try:return kinetics(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/extreme/stepped-prism")
    def stepped_prism_route(data:SteppedPrism,request:Request,user=Depends(current_user)):
        limit(request,"cosmos-extreme-prism")
        try:return stepped_prism(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    return router
