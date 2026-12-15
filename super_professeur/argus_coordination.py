"""Explicit confirmation before cross-modal scientific action, no raw media persistence."""
import re
from .argus_scientific import equation
from .athena_multimodal import speech_text
from .science import digest

def equation_lesson(text,source_sha256,source_kind,*,confirmed=False,language="fr"):
    if source_kind not in ("image","document","audio","text") or confirmed is not True or not isinstance(source_sha256,str) or not re.fullmatch("[a-f0-9]{64}",source_sha256):
        raise ValueError("Confirmed transcription and declared source fingerprint required")
    if language not in ("fr","en"):raise ValueError("Unsupported language")
    # Reuse the existing exact linear grammar. Do not relabel a non-image input as an image.
    result=equation(text,source_sha256,confirmed=True)
    solution=result["solution"]
    a,b,c=result["coefficients"]
    if language=="fr":
        message=f"Équation confirmée. Coefficients : {a}, {b}, {c}. "
        message+=("La solution est "+solution["solution"]+".") if solution["kind"]=="unique" else ("Une infinité de solutions." if solution["kind"]=="infinite" else "Aucune solution.")
    else:
        message=f"Confirmed equation. Coefficients: {a}, {b}, {c}. "
        message+=("The solution is "+solution["solution"]+".") if solution["kind"]=="unique" else ("Infinitely many solutions." if solution["kind"]=="infinite" else "No solution.")
    data={"source_kind":source_kind,"declared_source_sha256":source_sha256,"confirmed_transcript":text,
          "coefficients":[a,b,c],"solution":solution,"speech":speech_text(message,language),
          "source_bytes_verified":False,"recognition_accuracy_verified":False,
          "human_confirmation_required":True,"scientific_calculation_verified":True,
          "audio_generated":False,"training_allowed":False,"free_form_reasoning":False}
    return data|{"report_sha256":digest(data)}
