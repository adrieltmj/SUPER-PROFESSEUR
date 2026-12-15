"""Bounded operator-supplied multimodal reference scoring; no independence claim."""
import unicodedata
from fractions import Fraction as F
from .math_tools import rational
from .science import digest

def distance(a,b):
    prev=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):row.append(min(prev[j]+1,row[-1]+1,prev[j-1]+(x!=y)))
        prev=row
    return prev[-1]

def normalize(text):
    if not isinstance(text,str) or len(text)>512:raise ValueError("Text exceeds scoring budget")
    return " ".join(unicodedata.normalize("NFC",text).casefold().split())

def evaluate(cases):
    if not isinstance(cases,list) or not 1<=len(cases)<=12:raise ValueError("Expected 1–12 reference cases")
    seen=set();rows=[];groups={}
    for r in cases:
        if not isinstance(r,dict) or set(r)!={"id","kind","expected","actual"} or not isinstance(r["id"],str) or not 1<=len(r["id"])<=80 or r["id"] in seen:
            raise ValueError("Invalid case")
        seen.add(r["id"]);kind=r["kind"]
        if kind in ("asr","ocr"):
            a,b=normalize(r["expected"]),normalize(r["actual"])
            if not a:raise ValueError("Nonempty reference text required")
            ce,we=distance(a,b),distance(a.split(),b.split())
            row={"id":r["id"],"kind":kind,"character_errors":ce,"reference_characters":len(a),"word_errors":we,"reference_words":len(a.split()),"exact_match":a==b}
            g=groups.setdefault(kind,{"cases":0,"character_errors":0,"reference_characters":0,"word_errors":0,"reference_words":0,"exact":0})
            for k in ("character_errors","reference_characters","word_errors","reference_words"):g[k]+=row[k]
        elif kind in ("equation","plot"):
            a=rational(r["expected"])
            b=None if r["actual"] is None else rational(r["actual"])
            row={"id":r["id"],"kind":kind,"absolute_error":str(abs(a-b)) if b is not None else None,"exact_match":b==a,"abstained":b is None}
            g=groups.setdefault(kind,{"cases":0,"exact":0,"abstained":0});g["abstained"]+=int(b is None)
        else:raise ValueError("Unsupported evaluation kind")
        g["cases"]+=1;g["exact"]+=int(row["exact_match"]);rows.append(row)
    for kind,g in groups.items():
        if kind in ("asr","ocr"):
            g["character_error_rate"]=str(F(g["character_errors"],g["reference_characters"]))
            g["word_error_rate"]=str(F(g["word_errors"],g["reference_words"]))
    data={"cases":rows,"groups":groups,"input_sha256":digest(cases),"reference_provenance_verified":False,
          "engine_execution_verified":False,"independent_benchmark":False,"multimodal_accuracy_certified":False}
    return data|{"report_sha256":digest(data)}
