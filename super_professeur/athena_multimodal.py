"""Structured lesson cards, voice text adapters, and exact private document excerpts."""
import re
from .science import digest
from .prometheus_publications import sections
from .prometheus_media import table

def table_lesson(csv_text):
    report=table(csv_text)
    activities=[]
    for col in report["numeric_columns"][:6]:
        activities.append({"question":"Calcule la moyenne de la colonne "+col["column"]+".",
                           "method":"Additionne les valeurs, puis divise par leur nombre.",
                           "answer":col["mean"],"count":col["count"]})
    data={"kind":"table_lesson","headers":report["header"],"rows":report["rows"],
          "activities":activities,"source_sha256":report["source_sha256"],
          "visual_recognition_performed":False,"scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}

def document_lesson(documents,owner,doi):
    report=sections(documents,owner,doi)
    cards=[]
    for r in report["sections"][:12]:
        cards.append({"section":r["section"],"question":"Que dit ce passage et quelles sont ses limites ?",
                      "excerpt":r["excerpt"],"doi":doi,"start":r["start"],"end":r["end"],
                      "document_sha256":r["document_sha256"],"license":r["license"],"attribution":r["attribution"],
                      "scientific_claim_verified":False})
    return {"cards":cards,"source_report_sha256":report["report_sha256"],
            "automatic_image_understanding":False,"scientific_claim_verified":False}

def speech_text(text,language="fr"):
    if not isinstance(text,str) or not text.strip() or len(text)>4000 or language not in ("fr","en"):
        raise ValueError("Invalid speech request")
    # Plain text only; no SSML, file paths or commands.
    text=" ".join(text.split())
    if any(ord(c)<32 or c in "<>" for c in text):raise ValueError("Plain text required")
    pieces=[];current=""
    for word in text.split():
        if len(word)>240:raise ValueError("Speech token too long")
        if len(current)+len(word)+1>240:
            pieces.append(current);current=""
        current=(current+" "+word).strip()
    if current:pieces.append(current)
    return {"language":language,"segments":pieces,"format":"plain_text",
            "audio_generated":False,"device_speech_engine_required":True}

def transcript(text,language="fr",confirmed=False):
    if confirmed is not True or not isinstance(text,str) or not 1<=len(text.strip())<=2000 or language not in ("fr","en"):
        raise ValueError("Explicitly confirmed transcript required")
    data={"text":text.strip(),"language":language,"origin":"user_confirmed_transcript",
          "audio_recognition_performed":False,"automatically_submitted_as_answer":False}
    return data|{"report_sha256":digest(data)}
