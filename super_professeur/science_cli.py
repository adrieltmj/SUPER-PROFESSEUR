"""Local operator command. No network unless explicitly authorized per invocation."""
import argparse
import json
from .config import Settings
from .storage import Store
from .science import Science
from .crossref import acquire,AcquisitionError

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    parser.add_argument("--rows",type=int,default=10)
    parser.add_argument("--allow-network",action="store_true")
    args=parser.parse_args()
    if not args.allow_network:
        parser.error("Explicit network authorization required. Only enter public research topics.")
    try:
        records=acquire(args.query,args.rows)
        store=Store(Settings.from_env().database);store.initialize()
        science=Science(store);science.initialize()
        n=science.ingest(records)
    except (ValueError,AcquisitionError) as exc:
        parser.exit(1,str(exc)+"\n")
    print(json.dumps({"stored":n,"status":"metadata_only","scientific_claim_verified":False}))

if __name__=="__main__":
    main()
