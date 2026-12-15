"""Opt-in local audio, pixel analysis and OCR. Trusted operator CLI only."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import wave
from .science import digest

MAX_IMAGE=4*1024**2
MAX_AUDIO=4*1024**2

def read_file(path,limit):
    p=Path(path)
    if p.is_symlink() or not p.is_file():raise ValueError("Trusted regular file required")
    with p.open("rb") as f:data=f.read(limit+1)
    if not data or len(data)>limit:raise ValueError("File outside size budget")
    return data

def sha(raw):return hashlib.sha256(raw).hexdigest()
def seal(data):return data|{"report_sha256":digest(data)}
def permit(allow_compute):
    if allow_compute is not True:raise ValueError("Explicit local compute authorization required")

def pcm(raw,*,sample_rate=None,max_seconds=30):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_AUDIO:raise ValueError("Invalid audio size")
    try:
        with wave.open(io.BytesIO(raw),"rb") as w:
            rate=w.getframerate();n=w.getnframes()
            if w.getnchannels()!=1 or w.getsampwidth()!=2 or w.getcomptype()!="NONE" or not 8000<=rate<=48000 or not 0<n<=rate*max_seconds or (sample_rate is not None and rate!=sample_rate):
                raise ValueError("Expected bounded mono PCM16 WAV")
            audio=w.readframes(n)
            if len(audio)!=2*n:raise ValueError("Truncated audio")
    except (wave.Error,EOFError) as exc:raise ValueError("Invalid WAV") from exc
    return rate,n,audio

def recognize(path,model_directory,language="fr",*,allow_compute=False):
    permit(allow_compute)
    if language not in ("fr","en"):raise ValueError("Unsupported declared language")
    raw=read_file(path,MAX_AUDIO);rate,n,audio=pcm(raw,sample_rate=16000)
    model=Path(model_directory)
    if model.is_symlink() or not model.is_dir():raise ValueError("Preinstalled trusted Vosk model directory required")
    from vosk import Model,KaldiRecognizer
    # Explicit path: no language-based automatic model download.
    rec=KaldiRecognizer(Model(str(model.resolve())),rate)
    parts=[]
    def collect(value):
        text=json.loads(value).get("text")
        if not isinstance(text,str) or len(text)>4000:raise ValueError("Invalid recognizer response")
        if text.strip():parts.append(text.strip())
        if sum(map(len,parts))+len(parts)>4000:raise ValueError("Transcript exceeds budget")
    for i in range(0,len(audio),8000):
        if rec.AcceptWaveform(audio[i:i+8000]):collect(rec.Result())
    collect(rec.FinalResult())
    return seal({"engine":"vosk_local","audio_sha256":sha(raw),"language_declared":language,
                 "duration_s":n/rate,"transcript":" ".join(parts),"recognition_performed":True,
                 "human_confirmation_required":True,"accuracy_qualified":False,"network_requested":False})

def synthesize(text,destination,language="fr",*,allow_compute=False):
    permit(allow_compute)
    if language not in ("fr","en") or not isinstance(text,str) or not 1<=len(text.strip())<=500 or any(ord(c)<32 or c in "<>" for c in text):
        raise ValueError("Expected short plain speech text")
    target=Path(destination)
    if target.exists() or target.is_symlink():raise ValueError("Output must be new")
    exe=shutil.which("espeak-ng")
    if exe is None:raise RuntimeError("Install eSpeak NG locally")
    with tempfile.TemporaryDirectory(prefix="argus-") as temp:
        out=Path(temp)/"speech.wav"
        subprocess.run([exe,"-v",language,"-s","150","-w",str(out),"--stdin"],input=text.encode("utf-8"),
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30,check=True)
        raw=read_file(out,MAX_AUDIO);rate,n,_=pcm(raw,max_seconds=60)
        with target.open("xb") as f:f.write(raw)
    return seal({"engine":"espeak-ng","audio_sha256":sha(raw),"duration_s":n/rate,"sample_rate":rate,
                 "language":language,"audio_generated":True,"natural_voice_quality_qualified":False,"network_requested":False})

def pgm(raw):
    # Strict raw grayscale subset: P5, dimensions, 255, LF, pixels. No external decoder.
    if not isinstance(raw,bytes) or len(raw)>MAX_IMAGE:raise ValueError("Invalid image size")
    m=re.match(rb"P5\n([1-9][0-9]{0,3}) ([1-9][0-9]{0,3})\n255\n",raw)
    if not m:raise ValueError("Expected canonical binary PGM P5")
    w,h=map(int,m.groups());pixels=raw[m.end():]
    if w>2048 or h>2048 or len(pixels)!=w*h:raise ValueError("Image dimensions or length invalid")
    return w,h,pixels

def inspect_image(path):
    raw=read_file(path,MAX_IMAGE);w,h,p=pgm(raw)
    hist=[0]*256
    for v in p:hist[v]+=1
    count=len(p);mean=sum(i*n for i,n in enumerate(hist))/count
    dark=[None,None,None,None];n=0
    for i,v in enumerate(p):
        if v>=128:continue
        x,y=i%w,i//w;n+=1
        dark=[x if dark[0] is None else min(x,dark[0]),y if dark[1] is None else min(y,dark[1]),
              x if dark[2] is None else max(x,dark[2]),y if dark[3] is None else max(y,dark[3])]
    return seal({"image_sha256":sha(raw),"width":w,"height":h,"mean_gray":mean,"histogram":hist,
                 "dark_fraction":n/count,"dark_bounding_box_xyxy":dark if n else None,
                 "pixel_analysis_performed":True,"semantic_understanding_performed":False,
                 "scope":"strict_grayscale_pixel_analysis"})

def ocr(path,language="fr",*,allow_compute=False):
    permit(allow_compute)
    if language not in ("fr","en"):raise ValueError("Unsupported OCR language")
    raw=read_file(path,MAX_IMAGE);w,h,_=pgm(raw)
    exe=shutil.which("tesseract")
    if exe is None:raise RuntimeError("Install Tesseract and local language data")
    with tempfile.TemporaryDirectory(prefix="argus-") as temp:
        source=Path(temp)/"page.pgm";source.write_bytes(raw)
        out=Path(temp)/"result"
        subprocess.run([exe,str(source),str(out),"-l",{"fr":"fra","en":"eng"}[language],"--psm","6"],
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30,check=True)
        result=Path(str(out)+".txt")
        if not result.is_file() or result.is_symlink():raise RuntimeError("OCR output unavailable")
        with result.open("rb") as f:data=f.read(48001)
        if len(data)>48000:raise ValueError("OCR output exceeds budget")
        text=data.decode("utf-8").strip()
        if len(text)>12000:raise ValueError("OCR text exceeds budget")
    return seal({"engine":"tesseract_local","image_sha256":sha(raw),"language":language,"text":text,
                 "width":w,"height":h,"ocr_performed":True,"handwriting_accuracy_qualified":False,
                 "human_confirmation_required":True,"scientific_claim_verified":False,"network_requested":False})

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest="action",required=True)
    a=s.add_parser("recognize");a.add_argument("path");a.add_argument("--model-directory",required=True);a.add_argument("--language",choices=("fr","en"),default="fr");a.add_argument("--allow-compute",action="store_true")
    a=s.add_parser("synthesize");a.add_argument("text");a.add_argument("destination");a.add_argument("--language",choices=("fr","en"),default="fr");a.add_argument("--allow-compute",action="store_true")
    a=s.add_parser("inspect");a.add_argument("path")
    a=s.add_parser("ocr");a.add_argument("path");a.add_argument("--language",choices=("fr","en"),default="fr");a.add_argument("--allow-compute",action="store_true")
    v=vars(p.parse_args());action=v.pop("action")
    result={"recognize":recognize,"synthesize":synthesize,"inspect":inspect_image,"ocr":ocr}[action](**v)
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
if __name__=="__main__":main()
