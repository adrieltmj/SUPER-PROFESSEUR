from typing import Literal,Any
from fastapi import APIRouter,Depends,HTTPException,Request
from pydantic import BaseModel,Field,StrictInt
from .titan_resources import startup
from .titan_autotune import recommend
from .titan_compute import hardware
from .titan_thermal import policy as thermal_policy,temperatures
from .titan_offline import calculate,explain
from .titan_extreme import model_budget,guarded_batch,runtime as extreme_runtime

class OfflineBatch(BaseModel):
    tasks:list[dict[str,Any]]=Field(min_length=1,max_length=16)
    mode:Literal["eco","balanced","performance"]="eco"
class OfflineLesson(BaseModel):
    goal:Literal["kinetic_energy","series_power","weighted_mean","linear_equation"]
    inputs:dict[str,str]
    mode:Literal["hint","worked_example"]="hint"

class ModelBudget(BaseModel):
    parameters:StrictInt
    weight_bits:StrictInt
    layers:StrictInt
    kv_heads:StrictInt
    head_dim:StrictInt
    context_tokens:StrictInt
    batch_size:StrictInt
    kv_bits:StrictInt
    available_bytes:StrictInt
    overhead_mib:StrictInt=512

def build_runtime_router(current_user,limit):
    router=APIRouter(prefix="/v3/titan",tags=["titan-runtime"])
    @router.get("/runtime")
    def runtime(request:Request,user=Depends(current_user)):
        limit(request,"titan-runtime")
        return request.app.state.titan_startup
    @router.get("/runtime/budget")
    def budget(request:Request,mode:Literal["eco","balanced","performance"]="balanced",user=Depends(current_user)):
        limit(request,"titan-runtime-budget")
        return recommend(hardware(),mode)
    @router.get("/runtime/thermal")
    def thermal(request:Request,mode:Literal["eco","balanced","performance"]="balanced",user=Depends(current_user)):
        limit(request,"titan-runtime-thermal")
        return thermal_policy(hardware(),temperatures(),mode)
    @router.post("/offline/calculate")
    def batch(data:OfflineBatch,request:Request,user=Depends(current_user)):
        limit(request,"titan-offline-compute")
        try:return calculate(data.tasks,startup(data.mode)["hardware"],data.mode)
        except (ValueError,TypeError,RecursionError) as exc:raise HTTPException(422,str(exc))
    @router.post("/offline/explain")
    async def lesson(data:OfflineLesson,request:Request,user=Depends(current_user)):
        limit(request,"titan-offline-lesson")
        try:return await explain(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/extreme/runtime")
    def dynamic_runtime(request:Request,mode:Literal["eco","balanced","performance"]="balanced",user=Depends(current_user)):
        limit(request,"titan-extreme-runtime")
        return extreme_runtime(mode)
    @router.post("/extreme/model-budget")
    def memory_estimate(data:ModelBudget,request:Request,user=Depends(current_user)):
        limit(request,"titan-extreme-memory")
        try:return model_budget(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/extreme/offline")
    def guarded(data:OfflineBatch,request:Request,user=Depends(current_user)):
        limit(request,"titan-extreme-offline")
        try:return guarded_batch(data.tasks,data.mode,allow_compute=True)
        except (ValueError,TypeError,RecursionError) as exc:raise HTTPException(422,str(exc))
    return router
