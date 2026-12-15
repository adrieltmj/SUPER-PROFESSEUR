"""Confirmed French voice-text commands for an explicitly selected exercise."""
import unicodedata
from .athena_tutor import tutor
from .athena_multimodal import speech_text
from .science import digest

async def turn(text,goal,inputs,*,confirmed=False):
    if confirmed is not True or not isinstance(text,str) or not 1<=len(text.strip())<=200:
        raise ValueError("Explicitly confirmed short transcript required")
    command=" ".join(unicodedata.normalize("NFC",text).casefold().strip(" .!?").split())
    if command in ("indice","aide","donne un indice"):
        mode="hint"
    elif command in ("exemple","solution","montre la solution"):
        mode="worked_example"
    else:
        return {"status":"clarification_required","speech":speech_text("Dis indice ou montre la solution.", "fr"),
                "automatic_action_performed":False,"free_form_conversation":False}
    result=await tutor(goal,inputs,mode=mode,allow_model=False)
    spoken=" ".join(result["method"])
    if mode=="worked_example":spoken+=" Résultat : "+str(result["answer"])+" "+result["unit"]+"."
    data={"status":"answered","mode":mode,"tutor":result,"speech":speech_text(spoken,"fr"),
          "transcript_confirmed":True,"audio_generated":False,"free_form_conversation":False}
    return data|{"report_sha256":digest(data)}
