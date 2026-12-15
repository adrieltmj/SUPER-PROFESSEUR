"""Structured table and human-annotated media evidence, not automatic perception."""
import csv
import io
import re
from .science import digest
from .math_tools import rational

def table(text):
    if not isinstance(text,str) or not 1<=len(text)<=12000 or "\x00" in text:
        raise ValueError("Invalid CSV text")
    try:rows=list(csv.reader(io.StringIO(text),strict=True))
    except csv.Error as exc:raise ValueError("Invalid CSV") from exc
    if not 2<=len(rows)<=101 or not 1<=len(rows[0])<=12 or any(len(r)!=len(rows[0]) for r in rows):
        raise ValueError("Expected rectangular header and 1–100 records")
    header=[h.strip() for h in rows[0]]
    if len(set(header))!=len(header) or any(not h or len(h)>80 for h in header):
        raise ValueError("Invalid headers")
    if any(len(c)>200 for row in rows[1:] for c in row):raise ValueError("Cell exceeds bound")
    stats=[]
    for j,h in enumerate(header):
        try:values=[rational(row[j].strip()) for row in rows[1:]]
        except ValueError:continue
        stats.append({"column":h,"count":len(values),"min":str(min(values)),"max":str(max(values)),
                      "mean":str(sum(values)/len(values))})
    data={"kind":"csv_table","header":header,"rows":rows[1:],"numeric_columns":stats,
          "source_sha256":digest(text),"units_inferred":False,"scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}

def annotation(kind,asset_sha256,text,*,rights_confirmed=False):
    if kind not in ("image_description","audio_transcript","video_transcript") or not isinstance(asset_sha256,str) or not re.fullmatch("[a-f0-9]{64}",asset_sha256) or not isinstance(text,str) or not text.strip() or len(text)>12000 or rights_confirmed is not True:
        raise ValueError("Invalid annotation or missing rights declaration")
    data={"kind":kind,"declared_asset_sha256":asset_sha256,"text":text,
          "annotation_origin":"user_supplied","media_bytes_verified":False,"automatic_perception_performed":False,
          "rights_independently_verified":False,"scientific_claim_verified":False}
    return data|{"report_sha256":digest(data)}
