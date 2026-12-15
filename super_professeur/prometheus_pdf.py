"""Local Linux-only PDF text extraction for trusted, authorized files.

Process resource limits are not a sandbox. Never expose this CLI as an upload API.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from .prometheus_documents import MAX_TEXT

MAX_PDF=5*1024*1024
MAX_OUTPUT=160*1024
PARSER="/usr/bin/pdftotext"
# Run in a fresh Python process to avoid preexec_fn in a multi-threaded process.
WORKER="""import resource,os,sys
resource.setrlimit(resource.RLIMIT_CPU,(8,8))
resource.setrlimit(resource.RLIMIT_AS,(384*1024*1024,384*1024*1024))
resource.setrlimit(resource.RLIMIT_FSIZE,(163840,163840))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
os.execv(sys.argv[1],sys.argv[1:])
"""

def extract_pdf(path,*,rights_confirmed=False):
    if rights_confirmed is not True:
        raise ValueError("Explicit authorization required")
    if sys.platform!="linux" or not os.path.isfile(PARSER):
        raise RuntimeError("Supported Linux pdftotext executable required")
    # Only local regular files, read at most MAX_PDF+1 bytes.
    with open(path,"rb") as f:
        import stat
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError("Regular PDF file required")
        data=f.read(MAX_PDF+1)
    if not data.startswith(b"%PDF-") or len(data)>MAX_PDF:
        raise ValueError("Invalid PDF or size exceeds 5 MiB")
    with tempfile.TemporaryDirectory(prefix="sp-pdf-") as folder:
        source=Path(folder)/"input.pdf"
        output=Path(folder)/"output.txt"
        source.write_bytes(data)
        try:
            subprocess.run([sys.executable,"-I","-c",WORKER,PARSER,"-f","1","-l","20","-enc","UTF-8",str(source),str(output)],
                           cwd=folder,env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","HOME":folder},
                           stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                           timeout=12,check=True)
            with output.open("rb") as f:
                raw=f.read(MAX_OUTPUT+1)
        except (subprocess.SubprocessError,OSError) as exc:
            raise RuntimeError("PDF parser failed or exceeded resource limits") from exc
    if len(raw)>MAX_OUTPUT:
        raise ValueError("PDF extraction output too large")
    text=raw.decode("utf-8",errors="strict").replace("\x00","")
    if not text.strip():
        raise ValueError("No extractable text; scanned or encrypted PDFs unsupported")
    if len(text)>MAX_TEXT:
        raise ValueError("Extracted text exceeds document capacity; select a smaller PDF")
    return {"text":text,"pdf_sha256":hashlib.sha256(data).hexdigest(),
            "text_sha256":hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "page_range_requested":[1,20],"complete_document_verified":False,
            "rights_status":"user_declared_not_independently_verified","scientific_claim_verified":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf")
    p.add_argument("--rights-confirmed",action="store_true")
    a=p.parse_args()
    try:
        result=extract_pdf(a.pdf,rights_confirmed=a.rights_confirmed)
    except (ValueError,RuntimeError,OSError) as exc:
        p.exit(1,str(exc)+"\n")
    print(json.dumps(result,ensure_ascii=False))

if __name__=="__main__":
    main()
