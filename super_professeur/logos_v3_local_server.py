"""Local explicit experimental server. Default teaching API stays symbolic."""
import argparse
from pathlib import Path
from .logos_v3_provider import VerifiedV3
from .logos_omega_teaching_api import create_app

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--adapter",type=Path,required=True)
    p.add_argument("--confirm-experimental",action="store_true")
    p.add_argument("--port",type=int,default=8765)
    a=p.parse_args()
    if not a.confirm_experimental or not 1024<=a.port<=65535:
        p.error("Explicit authorization and valid local port required")
    provider=VerifiedV3.load(a.adapter,confirm=True)
    import uvicorn
    uvicorn.run(create_app(experimental_provider=provider),host="127.0.0.1",port=a.port,workers=1,access_log=False)

if __name__=="__main__":main()
