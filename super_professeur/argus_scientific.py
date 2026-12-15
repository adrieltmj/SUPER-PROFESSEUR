"""Bounded scientific perception: confirmed OCR, calibrated plots, frame dossiers."""
import re
from fractions import Fraction as F
from .math_tools import rational,solve_linear
from .argus_local import read_file,pgm,MAX_IMAGE,sha,inspect_image,seal,permit
from .science import digest

NUM=r"(?:[0-9]{1,12}(?:\.[0-9]{1,8})?|[0-9]{1,12}/[0-9]{1,12})"
EQUATION=re.compile(rf"\s*([+-]?)\s*({NUM})?\s*x\s*(?:([+-])\s*({NUM}))?\s*=\s*([+-]?)\s*({NUM})\s*\Z")

def equation(text,image_sha256,*,confirmed=False):
    if confirmed is not True or not isinstance(text,str) or not 1<=len(text)<=160 or not isinstance(image_sha256,str) or not re.fullmatch("[0-9a-f]{64}",image_sha256):
        raise ValueError("Confirmed transcription and declared image fingerprint required")
    m=EQUATION.fullmatch(text.replace("−","-"))
    if not m:raise ValueError("Supported equation format: ax + b = c")
    sa,a,sb,b,sc,c=m.groups()
    a=rational(sa+(a or "1"));b=rational((sb or "")+(b or "0"));c=rational(sc+c)
    result=solve_linear(str(a),str(b),str(c))
    return seal({"declared_image_sha256":image_sha256,"confirmed_transcript":text,
                 "coefficients":list(map(str,(a,b,c))),"solution":result,
                 "scope":"confirmed_linear_equation_transcript","image_bytes_verified":False,
                 "ocr_accuracy_verified":False,"semantic_image_understanding":False})

def equation_from_image(path,confirmed_text,*,confirmed=False):
    # Compare the operator-confirmed text to a real, bounded image identity; never infer accuracy.
    raw=read_file(path,MAX_IMAGE);pgm(raw)
    report=equation(confirmed_text,sha(raw),confirmed=confirmed)
    report.pop("report_sha256")
    report["image_bytes_verified"]=True
    return seal(report)

def digitize(path,region,x_min,x_max,y_min,y_max,columns,*,threshold=128,allow_compute=False):
    permit(allow_compute)
    raw=read_file(path,MAX_IMAGE);w,h,pixels=pgm(raw)
    if not isinstance(region,list) or len(region)!=4 or any(type(v) is not int for v in region):
        raise ValueError("Region is [left,top,right,bottom] inclusive")
    left,top,right,bottom=region
    if not 0<=left<right<w or not 0<=top<bottom<h:raise ValueError("Region outside image")
    a,b,c,d=map(rational,(x_min,x_max,y_min,y_max))
    if a>=b or c>=d:raise ValueError("Increasing axis calibration required")
    if type(threshold) is not int or not 1<=threshold<=255 or not isinstance(columns,list) or not 1<=len(columns)<=64 or any(type(x) is not int or not left<=x<=right for x in columns) or len(set(columns))!=len(columns):
        raise ValueError("Invalid sample columns or threshold")
    rows=[]
    for x in sorted(columns):
        ys=[y for y in range(top,bottom+1) if pixels[y*w+x]<threshold]
        runs=[]
        for y in ys:
            if not runs or y!=runs[-1][-1]+1:runs.append([y])
            else:runs[-1].append(y)
        value=a+(b-a)*F(x-left,right-left)
        r={"pixel_x":x,"x":str(value),"dark_runs":len(runs),"y":None,"status":"missing"}
        if len(runs)==1:
            center=F(runs[0][0]+runs[0][-1],2)
            r.update(y=str(d-(d-c)*(center-top)/(bottom-top)),status="single_dark_run",pixel_y=str(center),
                     dark_run_height=len(runs[0]))
        elif len(runs)>1:r["status"]="ambiguous"
        rows.append(r)
    return seal({"image_sha256":sha(raw),"region":region,"points":rows,"threshold":threshold,
                 "calibration":{"x_min":str(a),"x_max":str(b),"y_min":str(c),"y_max":str(d)},
                 "axis_calibration_user_supplied":True,"plot_assumption":"one dark trace per sampled column; no axes or grid within region",
                 "axis_labels_recognized":False,"scientific_claim_verified":False})

def frame_dossier(frames,captions,*,allow_compute=False):
    permit(allow_compute)
    if not isinstance(frames,list) or not 1<=len(frames)<=8 or not isinstance(captions,list) or len(captions)>16:
        raise ValueError("Expected 1–8 sampled frames and at most 16 captions")
    def timestamp(v):
        if type(v) is not int or not 0<=v<=300000:raise ValueError("Timestamp outside 0–300000 ms")
        return v
    segments=[];last=0
    for r in captions:
        if not isinstance(r,dict) or set(r)!={"start_ms","end_ms","text"}:raise ValueError("Invalid caption")
        a,b=timestamp(r["start_ms"]),timestamp(r["end_ms"]);text=r["text"]
        if not last<=a<b or not isinstance(text,str) or not 1<=len(text.strip())<=500:raise ValueError("Ordered nonoverlapping captions required")
        segments.append({"start_ms":a,"end_ms":b,"text":text.strip()});last=b
    out=[];previous=-1
    for r in frames:
        if not isinstance(r,dict) or set(r)!={"timestamp_ms","path"} or not isinstance(r["path"],str):raise ValueError("Invalid sampled frame")
        t=timestamp(r["timestamp_ms"])
        if t<=previous:raise ValueError("Strictly increasing frame timestamps required")
        previous=t;image=inspect_image(r["path"])
        out.append({"timestamp_ms":t,"image_sha256":image["image_sha256"],"width":image["width"],"height":image["height"],
                    "mean_gray":image["mean_gray"],"dark_bounding_box_xyxy":image["dark_bounding_box_xyxy"],
                    "captions":[s["text"] for s in segments if s["start_ms"]<=t<s["end_ms"]]})
    return seal({"frames":out,"captions_sha256":digest(segments),"scope":"operator_sampled_frame_sequence_and_declared_captions",
                 "video_container_decoded":False,"caption_accuracy_verified":False,"temporal_semantics_verified":False,
                 "scientific_claim_verified":False,"training_allowed":False})
