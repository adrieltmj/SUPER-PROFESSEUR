"""Explicit local media adapters for trusted operators, with bounded data formats."""
import io
import json
import math
import hashlib
import struct
import subprocess
import tempfile
import wave
from pathlib import Path
from .argus_local import read_file,sha,seal,permit,pcm,recognize,ocr,inspect_image,MAX_AUDIO,MAX_IMAGE

MAX_SOURCE=8*1024**2

def normalize_wav(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_SOURCE:raise ValueError("Audio outside source budget")
    try:
        with wave.open(io.BytesIO(raw),"rb") as w:
            rate,n,channels=w.getframerate(),w.getnframes(),w.getnchannels()
            if rate not in (16000,32000,48000) or channels not in (1,2) or w.getsampwidth()!=2 or w.getcomptype()!="NONE" or not 0<n<=30*rate:
                raise ValueError("Expected mono/stereo PCM16 at 16, 32 or 48 kHz, up to 30 seconds")
            audio=w.readframes(n)
            if len(audio)!=2*n*channels:raise ValueError("Truncated WAV")
    except (wave.Error,EOFError) as exc:raise ValueError("Invalid WAV") from exc
    factor=rate//16000;block=channels*factor
    samples=struct.unpack("<"+"h"*(n*channels),audio)
    # Simple block-average downsampling with stereo mixing, not studio-grade filtering.
    out=[round(sum(samples[i:i+block])/block) for i in range(0,len(samples)-block+1,block)]
    if not out:raise ValueError("Audio too short")
    buf=io.BytesIO()
    with wave.open(buf,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000)
        w.writeframes(struct.pack("<"+"h"*len(out),*out))
    result=buf.getvalue();pcm(result,sample_rate=16000)
    return result,seal({"source_sha256":sha(raw),"normalized_sha256":sha(result),"source_sample_rate":rate,
                        "source_channels":channels,"normalized_sample_rate":16000,"normalized_channels":1,
                        "duration_s":len(out)/16000,"discarded_source_frames":n%factor,
                        "resampling_method":"block_average","speech_accuracy_qualified":False})

def recognize_wav(path,model_directory,language="fr",*,allow_compute=False):
    permit(allow_compute)
    raw,report=normalize_wav(read_file(path,MAX_SOURCE))
    with tempfile.TemporaryDirectory(prefix="argus-wave-") as tmp:
        p=Path(tmp)/"normalized.wav";p.write_bytes(raw)
        result=recognize(p,model_directory,language,allow_compute=True)
    return seal({"preprocessing":report,"recognition":result,"original_audio_sha256":report["source_sha256"],
                 "human_confirmation_required":True,"accuracy_qualified":False})

def file_digest(path,limit):
    p=Path(path)
    if p.is_symlink() or not p.is_file():raise ValueError("Trusted local regular file required")
    h=hashlib.sha256();n=0
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            n+=len(block)
            if n>limit:raise ValueError("Local file exceeds budget")
            h.update(block)
    if not n:raise ValueError("Empty local file")
    return h.hexdigest()

def neural_voice(text,destination,executable,model,language,expected_model_sha256,expected_config_sha256,*,allow_compute=False):
    """Piper-compatible installed CLI. No downloads or remote service requested."""
    permit(allow_compute)
    if language not in ("fr","en") or not isinstance(text,str) or not 1<=len(text.strip())<=500 or any(ord(c)<32 or c in "<>[] " and c!=" " for c in text):
        raise ValueError("Expected short plain speech text without markup")
    model=Path(model);exe=Path(executable)
    if not exe.is_absolute() or exe.is_symlink() or not exe.is_file() or model.suffix!=".onnx" or not model.is_absolute():
        raise ValueError("Explicit installed executable and ONNX voice paths required")
    config=Path(str(model)+".json")
    actual=file_digest(model,512*1024**2);cfg=file_digest(config,1024*1024)
    if actual!=expected_model_sha256 or cfg!=expected_config_sha256:raise ValueError("Voice fingerprint mismatch")
    meta=json.loads(read_file(config,1024*1024))
    lang=meta.get("language",{}) if isinstance(meta,dict) else {}
    code=lang.get("code","") if isinstance(lang,dict) else ""
    if not isinstance(code,str) or code.split("_")[0].split("-")[0]!=language:raise ValueError("Voice language not confirmed by configuration")
    target=Path(destination)
    if target.exists() or target.is_symlink():raise FileExistsError("Output must be new")
    with tempfile.TemporaryDirectory(prefix="argus-piper-") as tmp:
        out=Path(tmp)/"voice.wav"
        subprocess.run([str(exe),"-m",str(model),"-f",str(out)],input=text.encode("utf-8"),
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60,check=True,cwd=tmp)
        raw=read_file(out,MAX_AUDIO);rate,n,_=pcm(raw,max_seconds=60)
        with target.open("xb") as f:f.write(raw)
    return seal({"engine":"piper_compatible_local_cli","voice_model_sha256":actual,"voice_config_sha256":cfg,
                 "language":language,"audio_sha256":sha(raw),"duration_s":n/rate,"sample_rate":rate,
                 "audio_generated":True,"natural_voice_quality_qualified":False,"network_requested":False,
                 "distribution_rights_verified":False})

def photo_to_pgm(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_SOURCE:raise ValueError("Image outside source budget")
    from PIL import Image,ImageOps
    try:
        with Image.open(io.BytesIO(raw),formats=["JPEG","PNG"]) as im:
            fmt=im.format;w,h=im.size
            if not 1<=w<=4096 or not 1<=h<=4096 or w*h>8_000_000 or getattr(im,"n_frames",1)!=1:
                raise ValueError("Bounded single-frame JPEG/PNG required")
            im.load()
            gray=ImageOps.exif_transpose(im).convert("RGBA")
            white=Image.new("RGBA",gray.size,"white")
            white.alpha_composite(gray);gray=white.convert("L")
            gray.thumbnail((2048,2048),Image.Resampling.LANCZOS)
            # Leave room for the PGM header under the legacy 4 MiB bound.
            if gray.width*gray.height>MAX_IMAGE-64:gray.thumbnail((2047,2047),Image.Resampling.LANCZOS)
            w,h=gray.size;pgm=f"P5\n{w} {h}\n255\n".encode()+gray.tobytes()
    except (OSError,Image.DecompressionBombError) as exc:raise ValueError("Invalid image") from exc
    return pgm,seal({"source_sha256":sha(raw),"normalized_sha256":sha(pgm),"source_format":fmt,
                     "width":w,"height":h,"metadata_exported":False,"semantic_understanding_performed":False})

def photo(path,language="fr",*,read_text=False,allow_compute=False):
    permit(allow_compute)
    if type(read_text) is not bool:raise ValueError("Boolean OCR choice required")
    pgm,report=photo_to_pgm(read_file(path,MAX_SOURCE))
    with tempfile.TemporaryDirectory(prefix="argus-photo-") as tmp:
        p=Path(tmp)/"page.pgm";p.write_bytes(pgm)
        analysis=inspect_image(p)
        text=ocr(p,language,allow_compute=True) if read_text else None
    return seal({"preprocessing":report,"analysis":analysis,"ocr":text,
                 "human_confirmation_required":read_text,"scientific_claim_verified":False})

def document_pages(paths,language="fr",*,allow_compute=False):
    permit(allow_compute)
    if not isinstance(paths,list) or not 1<=len(paths)<=4 or any(not isinstance(p,str) for p in paths):
        raise ValueError("Expected one to four local photographs")
    pages=[];total=0
    for i,p in enumerate(paths,1):
        result=photo(p,language,read_text=True,allow_compute=True)
        text=result["ocr"]["text"];total+=len(text)
        if total>24000:raise ValueError("Combined OCR text budget exceeded")
        pages.append({"page":i,"image_sha256":result["preprocessing"]["source_sha256"],"text":text,
                      "ocr_report_sha256":result["ocr"]["report_sha256"]})
    return seal({"pages":pages,"human_confirmation_required":True,"handwriting_accuracy_qualified":False,
                 "document_semantics_verified":False,"training_allowed":False})
