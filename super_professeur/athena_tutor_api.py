from typing import Literal,Any
from fastapi import APIRouter,Depends,HTTPException,Request,Query
from pydantic import BaseModel,Field,StrictBool
from .athena_tutor import learning_plan,tutor
from .argus_dialogue import turn
from .argus_scientific import equation
from .argus_coordination import equation_lesson
from .argus_qualification import evaluate as argus_evaluate
from .athena_multimodal import speech_text,transcript,table_lesson,document_lesson

class TutorInput(BaseModel):
    goal:Literal["kinetic_energy","series_power","weighted_mean","linear_equation"]
    inputs:dict[str,str]
    mode:Literal["hint","worked_example"]="hint"
    allow_model:StrictBool=False
class TableInput(BaseModel):
    csv_text:str=Field(min_length=1,max_length=12000)
class SpeechInput(BaseModel):
    text:str=Field(min_length=1,max_length=4000)
    language:Literal["fr","en"]="fr"
class TranscriptInput(BaseModel):
    text:str=Field(min_length=1,max_length=2000)
    language:Literal["fr","en"]="fr"
    confirmed:StrictBool=False

class VoiceTurn(BaseModel):
    text:str=Field(min_length=1,max_length=200)
    goal:Literal["kinetic_energy","series_power","weighted_mean","linear_equation"]
    inputs:dict[str,str]
    confirmed:StrictBool=False

class PhotoEquation(BaseModel):
    text:str=Field(min_length=1,max_length=160)
    image_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
    confirmed:StrictBool=False
class MediaEvaluation(BaseModel):
    cases:list[dict[str,Any]]=Field(min_length=1,max_length=12)

class MediaLesson(BaseModel):
    text:str=Field(min_length=1,max_length=160)
    source_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
    source_kind:Literal["image","document","audio","text"]
    confirmed:StrictBool=False
    language:Literal["fr","en"]="fr"

def build_tutor_router(athena,documents,provider,current_user,limit):
    router=APIRouter(prefix="/v3/athena/tutor",tags=["athena-tutor"])
    @router.get("/plan")
    def plan(request:Request,minutes:int=Query(20,ge=5,le=60),user=Depends(current_user)):
        limit(request,"athena-tutor-plan")
        return learning_plan(athena,user["id"],minutes)
    @router.post("/explain")
    async def explain(data:TutorInput,request:Request,user=Depends(current_user)):
        limit(request,"athena-tutor-explain")
        try:return await tutor(**data.model_dump(),provider=provider)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/table")
    def table(data:TableInput,request:Request,user=Depends(current_user)):
        limit(request,"athena-tutor-table")
        try:return table_lesson(data.csv_text)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.get("/document")
    def document(request:Request,doi:str=Query(min_length=7,max_length=320),user=Depends(current_user)):
        limit(request,"athena-tutor-document")
        try:return document_lesson(documents,user["id"],doi)
        except LookupError:raise HTTPException(404,"Document unavailable")
    @router.post("/speech")
    def speech(data:SpeechInput,request:Request,user=Depends(current_user)):
        limit(request,"athena-tutor-speech")
        try:return speech_text(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/transcript")
    def transcription(data:TranscriptInput,request:Request,user=Depends(current_user)):
        limit(request,"athena-tutor-transcript")
        try:return transcript(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/voice-turn")
    async def voice_turn(data:VoiceTurn,request:Request,user=Depends(current_user)):
        limit(request,"athena-voice-turn")
        try:return await turn(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/photo-equation")
    def photo_equation(data:PhotoEquation,request:Request,user=Depends(current_user)):
        limit(request,"athena-photo-equation")
        try:return equation(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/media-evaluation")
    def media_evaluation(data:MediaEvaluation,request:Request,user=Depends(current_user)):
        limit(request,"athena-media-evaluation")
        try:return argus_evaluate(data.cases)
        except ValueError as exc:raise HTTPException(422,str(exc))
    @router.post("/media-equation-lesson")
    def media_lesson(data:MediaLesson,request:Request,user=Depends(current_user)):
        limit(request,"athena-media-equation-lesson")
        try:return equation_lesson(**data.model_dump())
        except ValueError as exc:raise HTTPException(422,str(exc))
    return router
