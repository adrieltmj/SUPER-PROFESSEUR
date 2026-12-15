from typing import Literal,Any
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field
from .logos_reasoning import plan
from .logos_ultimate import composite,affine,classify
from .logos_strategy import solve as strategy_solve,interval as strategy_interval
from .logos_dimension_plan import execute as dimension_execute
from .logos_analogy import compare as analogy_compare
from .logos_counterfactual import analyze as counterfactual_analyze
from .logos_bezout import gcd_certificate
from .logos_hybrid import answer
from .logos_proofs import division,verify
from .logos_advanced import causal_sensitivity,inverse,correct,interval

class Goal(BaseModel):
    goal:Literal["kinetic_energy","series_power","weighted_mean","linear_equation"]
    inputs:dict[str,str]
    allow_model:bool=False
class Polynomial(BaseModel):
    dividend:list[str]=Field(min_length=1,max_length=13)
    divisor:list[str]=Field(min_length=1,max_length=13)
class Certificate(Polynomial):
    quotient:list[str]=Field(min_length=1,max_length=13)
    remainder:list[str]=Field(min_length=1,max_length=13)

class InverseInput(BaseModel):
    goal:Literal["mass_from_energy","series_resistance","missing_group_mean"]
    inputs:dict[str,str]
class Correction(Goal):
    candidate:dict[str,str]
class IntervalInput(BaseModel):
    goal:Literal["kinetic_energy","series_power"]
    inputs:dict[str,list[str]]
class CausalInput(BaseModel):
    hypotheses:list[dict[str,Any]]=Field(min_length=2,max_length=4)
    outcome:str=Field(min_length=1,max_length=16)
    treatment:str=Field(min_length=1,max_length=16)
    observe:dict[str,bool]|None=None

class DimensionPlan(BaseModel):
    inputs:dict[str,Any]=Field(min_length=1,max_length=16)
    steps:list[dict[str,Any]]=Field(min_length=1,max_length=16)
    output:str=Field(min_length=1,max_length=24)
class Analogy(BaseModel):
    source:dict[str,str]
    target:dict[str,str]
    checks:list[dict[str,str]]=Field(min_length=1,max_length=12)
    predict:str=Field(max_length=64)
class Counterfactual(BaseModel):
    noise:dict[str,str]=Field(min_length=1,max_length=8)
    equations:dict[str,Any]=Field(min_length=1,max_length=12)
    outcome:str=Field(min_length=1,max_length=16)
    treatment:str=Field(min_length=1,max_length=16)
    observe:dict[str,Any]|None=None
class Bezout(BaseModel):
    left:list[str]=Field(min_length=1,max_length=13)
    right:list[str]=Field(min_length=1,max_length=13)

class StrategyInput(BaseModel):
    inputs:dict[str,str]=Field(max_length=16)
    candidate:dict[str,str]|None=None
class StrategyInterval(BaseModel):
    inputs:dict[str,list[str]]=Field(max_length=16)

class CompositeInput(BaseModel):
    facts:dict[str,str]=Field(max_length=8)
    candidate:dict[str,str]|None=None
class AffineInput(BaseModel):
    variables:list[str]=Field(min_length=1,max_length=8)
    equations:list[dict[str,Any]]=Field(min_length=1,max_length=12)
    goal:str=Field(min_length=1,max_length=16)
class ClaimInput(BaseModel):
    premises:list[Any]=Field(max_length=12)
    conclusion:Any

def build_logos_router(provider,current_user,limit):
    router=APIRouter(prefix="/v3/logos",tags=["logos"])
    @router.post("/plan")
    def planning(data:Goal,request:Request,user=Depends(current_user)):
        limit(request,"logos-plan")
        try:return plan(data.goal,data.inputs)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/solve")
    async def solving(data:Goal,request:Request,user=Depends(current_user)):
        limit(request,"logos-solve")
        try:return await answer(data.goal,data.inputs,provider,allow_model=data.allow_model)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/polynomial/divide")
    def divide(data:Polynomial,request:Request,user=Depends(current_user)):
        limit(request,"logos-division")
        try:return division(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/polynomial/verify")
    def check(data:Certificate,request:Request,user=Depends(current_user)):
        limit(request,"logos-certificate")
        try:return verify(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/causal/compare")
    def causal(data:CausalInput,request:Request,user=Depends(current_user)):
        limit(request,"logos-causal")
        try:return causal_sensitivity(**data.model_dump())
        except (ValueError,TypeError,RecursionError) as exc:raise HTTPException(422,"Invalid causal model")
    @router.post("/inverse")
    def invert(data:InverseInput,request:Request,user=Depends(current_user)):
        limit(request,"logos-inverse")
        try:return inverse(data.goal,data.inputs)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/correct")
    def correction(data:Correction,request:Request,user=Depends(current_user)):
        limit(request,"logos-correction")
        try:return correct(data.goal,data.inputs,data.candidate)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/interval")
    def uncertainty(data:IntervalInput,request:Request,user=Depends(current_user)):
        limit(request,"logos-interval")
        try:return interval(data.goal,data.inputs)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/dimension-plan")
    def dimension_plan(data:DimensionPlan,request:Request,user=Depends(current_user)):
        limit(request,"logos-dimension-plan")
        try:return dimension_execute(**data.model_dump())
        except (ValueError,TypeError,RecursionError) as exc:raise HTTPException(422,"Invalid dimensional calculation") from exc
    @router.post("/analogy")
    def analogy(data:Analogy,request:Request,user=Depends(current_user)):
        limit(request,"logos-analogy")
        try:return analogy_compare(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/causal/counterfactual")
    def counterfactual(data:Counterfactual,request:Request,user=Depends(current_user)):
        limit(request,"logos-counterfactual")
        try:return counterfactual_analyze(**data.model_dump())
        except (ValueError,TypeError,RecursionError) as exc:raise HTTPException(422,"Invalid causal model") from exc
    @router.post("/polynomial/bezout")
    def bezout(data:Bezout,request:Request,user=Depends(current_user)):
        limit(request,"logos-bezout")
        try:return gcd_certificate(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/strategy/solve")
    def strategy(data:StrategyInput,request:Request,user=Depends(current_user)):
        limit(request,"logos-strategy")
        try:return strategy_solve(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/strategy/interval")
    def strategy_range(data:StrategyInterval,request:Request,user=Depends(current_user)):
        limit(request,"logos-strategy-interval")
        try:return strategy_interval(data.inputs)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/ultimate/composite")
    def composite_route(data:CompositeInput,request:Request,user=Depends(current_user)):
        limit(request,"logos-ultimate-composite")
        try:return composite(**data.model_dump())
        except (ValueError,TypeError,RecursionError):raise HTTPException(422,"Invalid composite problem")
    @router.post("/ultimate/affine")
    def affine_route(data:AffineInput,request:Request,user=Depends(current_user)):
        limit(request,"logos-ultimate-affine")
        try:return affine(**data.model_dump())
        except (ValueError,TypeError,RecursionError):raise HTTPException(422,"Invalid affine problem")
    @router.post("/ultimate/claim")
    def claim_route(data:ClaimInput,request:Request,user=Depends(current_user)):
        limit(request,"logos-ultimate-claim")
        try:return classify(**data.model_dump())
        except (ValueError,TypeError,RecursionError):raise HTTPException(422,"Invalid logical claim")
    return router
