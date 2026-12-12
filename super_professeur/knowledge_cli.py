"""Local operator import. No remote ingestion or API write access."""
import argparse
import json
from pathlib import Path
from .config import Settings
from .storage import Store
from .knowledge import Knowledge,Document

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file",type=Path)
    parser.add_argument("--allow-curated",action="store_true",help="Confirm editorial review of supplied summaries")
    args=parser.parse_args()
    if args.file.stat().st_size>2_000_000:
        parser.error("File exceeds 2 MB")
    raw=json.loads(args.file.read_text(encoding="utf-8"))
    if not isinstance(raw,list):
        parser.error("Expected JSON list")
    docs=[Document(**item) for item in raw]
    if not args.allow_curated and any(d.status=="curated_reference" for d in docs):
        parser.error("Explicit review confirmation required")
    store=Store(Settings.from_env().database)
    store.initialize()
    knowledge=Knowledge(store)
    knowledge.initialize()
    knowledge.add(docs)
    print(f"Processed {len(docs)} document revisions")

if __name__=="__main__":
    main()
