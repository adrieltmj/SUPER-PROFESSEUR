"""Small in-process local benchmark; not production load qualification."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
import platform
import tempfile
import time
from .science import digest

def benchmark(requests=40,workers=2):
    if type(requests) is not int or not 10<=requests<=200 or type(workers) is not int or not 1<=workers<=4:
        raise ValueError("Expected 10–200 requests and 1–4 workers")
    from fastapi.testclient import TestClient
    from .main import create_app
    from .config import Settings
    with tempfile.TemporaryDirectory(prefix="sp-bench-") as directory:
        with TestClient(create_app(Settings(database=str(Path(directory)/"benchmark.sqlite")))) as client:
            def one(i):
                t=time.perf_counter()
                response=client.get("/ready" if i%2 else "/health")
                return time.perf_counter()-t,response.status_code
            t=time.perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:results=list(pool.map(one,range(requests)))
            elapsed=time.perf_counter()-t
    latencies=sorted(x*1000 for x,status in results)
    data={"requests":requests,"workers":workers,"successful":sum(status==200 for x,status in results),
          "elapsed_seconds":elapsed,"requests_per_second":requests/elapsed,
          "p50_ms":latencies[math.ceil(requests*.5)-1],"p95_ms":latencies[math.ceil(requests*.95)-1],
          "platform":platform.system(),"scope":"in_process_health_and_readiness",
          "production_load_certified":False,"network_server_tested":False}
    return data|{"report_sha256":digest(data)}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--requests",type=int,default=40);p.add_argument("--workers",type=int,default=2)
    a=p.parse_args();r=benchmark(a.requests,a.workers);print(json.dumps(r,indent=2))
    if r["successful"]!=r["requests"]:raise SystemExit(1)
if __name__=="__main__":main()
