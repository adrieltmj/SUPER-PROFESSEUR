"""Structured local scientific reports; escaped text, no active markup or TeX execution."""
from html import escape
import re

SECTIONS={"abstract":"Résumé","method":"Méthode","results":"Résultats","discussion":"Discussion","conclusion":"Conclusion"}
KEYS={"title","author","sections","equations","references"}
REF_KEYS={"authors","year","title","doi"}

def clean(value,limit,required=False,single=False):
    if type(value) is not str or len(value)>limit:raise ValueError("Invalid text length")
    if any(ord(c)<32 and c not in "\n\r\t" for c in value):raise ValueError("Control character")
    if any(0xD800<=ord(c)<=0xDFFF for c in value):raise ValueError("Invalid unicode")
    value=value.replace("\r\n","\n").replace("\r","\n").strip()
    if single and ("\n" in value or "\t" in value):raise ValueError("Single line required")
    if required and not value:raise ValueError("Required text")
    return value

def normalize(draft):
    if type(draft) is not dict or set(draft)!=KEYS:raise ValueError("Invalid document fields")
    title=clean(draft["title"],200,True,True)
    author=clean(draft["author"],200,single=True)
    sections=draft["sections"]
    if type(sections) is not dict or set(sections)!=set(SECTIONS):raise ValueError("Invalid report sections")
    sections={k:clean(sections[k],8000) for k in SECTIONS}
    equations=draft["equations"];refs=draft["references"]
    if type(equations) is not list or len(equations)>12 or type(refs) is not list or len(refs)>30:raise ValueError("Document item limit")
    equations=[clean(x,1000,True) for x in equations]
    references=[]
    for ref in refs:
        if type(ref) is not dict or set(ref)!=REF_KEYS:raise ValueError("Invalid reference")
        r={k:clean(ref[k],400 if k in ("title","authors") else 200, k in ("title","authors"), True) for k in ("authors","year","title","doi")}
        if r["year"] and not re.fullmatch(r"[0-9]{4}",r["year"]):raise ValueError("Invalid year")
        if r["doi"] and not re.fullmatch(r"10\.[0-9]{4,9}/[A-Za-z0-9._;()/:\-]+",r["doi"]):raise ValueError("Unsupported DOI syntax")
        references.append(r)
    out={"title":title,"author":author,"sections":sections,"equations":equations,"references":references}
    if len(str(out).encode("utf-8"))>180000:raise ValueError("Document size limit")
    return out

def markdown_text(text):
    # No user-supplied Markdown interpreted: escape punctuation and HTML.
    return re.sub(r"([\\\x60*_{}\[\]()#+\-.!|>~])",r"\\\1",escape(text,quote=False))

def compile_report(draft):
    d=normalize(draft)
    blocks=[{"type":"title","text":d["title"]}]
    if d["author"]:blocks.append({"type":"paragraph","text":d["author"]})
    for key,label in SECTIONS.items():
        if d["sections"][key]:
            blocks.extend([{"type":"heading","text":label},{"type":"paragraph","text":d["sections"][key]}])
    if d["equations"]:
        blocks.append({"type":"heading","text":"Équations — source LaTeX"})
        blocks.extend({"type":"code","text":x} for x in d["equations"])
    if d["references"]:
        blocks.append({"type":"heading","text":"Références bibliographiques (non vérifiées)"})
        for i,r in enumerate(d["references"],1):
            value=f'[{i}] {r["authors"]}. {r["title"]}.'
            if r["year"]:value+=f' ({r["year"]}).'
            if r["doi"]:value+=f' DOI : {r["doi"]}'
            blocks.append({"type":"paragraph","text":value})
    md=[];html=[]
    tags={"title":"h1","heading":"h2","paragraph":"p","code":"pre"}
    for b in blocks:
        kind=b["type"];t=b["text"];tag=tags[kind]
        html.append(f"<{tag}>{escape(t)}</{tag}>")
        if kind=="code":md.append("\n".join("    "+line for line in t.split("\n")))
        else:
            prefix={"title":"# ","heading":"## ","paragraph":""}[kind]
            md.append(prefix+markdown_text(t))
    document='<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src &#39;none&#39;; style-src &#39;unsafe-inline&#39;; base-uri &#39;none&#39;; form-action &#39;none&#39;"><title>'+escape(d["title"])+'</title><style>body{font:16px/1.6 system-ui,sans-serif;color:#172033;max-width:800px;margin:40px auto;padding:0 24px}h1,h2{line-height:1.25}h2{border-bottom:1px solid #bbb}p,pre{white-space:pre-wrap;overflow-wrap:anywhere}pre{background:#f0f4f8;padding:12px}@media print{body{margin:0;padding:0}h2{break-after:avoid}}</style></head><body>'+"\n".join(html)+'</body></html>'
    return {"draft":d,"blocks":blocks,"markdown":"\n\n".join(md)+"\n","html":document,
            "references_verified":False,"latex_compiled":False}
