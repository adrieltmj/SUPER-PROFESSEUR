"""RC4: bounded HTTP benchmark against an explicitly started local atelier.

Only fixed loopback paths and synthetic requests; no remote targets, redirects,
proxy, user data, or GPU. Measures client-observed latency, not server RSS.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import http.client
import json
import math
from statistics import median
from time import perf_counter, sleep
from . import professor_infinity_resources as resources

MAX_RESPONSE=2*1024*1024
CASES=("health","calculate","mesh")

def _integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:
        raise ValueError("Invalid load test limit")
    return v

def request_case(port,case):
    connection=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
    start=perf_counter()
    try:
        if case=="health":
            method,path,body="GET","/health",None
        elif case=="calculate":
            method,path,body="POST","/workspace/calculate",{"left":"3/4","operation":"add","right":"1/6"}
        elif case=="mesh":
            method,path,body="POST","/workspace/3d/solid",{"shape":"sphere","dimensions":["24"]}
        else:
            raise ValueError("Invalid workload")
        connection.request(method,path,body=None if body is None else json.dumps(body),
                           headers={"Content-Type":"application/json","Accept-Encoding":"identity"})
        response=connection.getresponse()
        raw=response.read(MAX_RESPONSE+1)
        if response.status!=200 or len(raw)>MAX_RESPONSE:
            return (perf_counter()-start)*1000,False
        data=json.loads(raw)
        if case=="health":
            ok=data.get("status")=="ready"
        elif case=="calculate":
            ok=data.get("value")=="11/12" and data.get("exact") is True
        else:
            ok=(len(data["vertices"])==266 and len(data["faces"])==288
                and data["volume_pi_factor_mm3"]=="2304")
        return (perf_counter()-start)*1000,ok
    except (OSError,http.client.HTTPException,ValueError,KeyError,TypeError,AttributeError,RecursionError):
        return (perf_counter()-start)*1000,False
    finally:
        connection.close()

def summarize(samples,elapsed):
    if not samples:
        return {"requests":0,"errors":0,"p50_ms":None,"p95_ms":None,"max_ms":None,
                "requests_per_second":0.0}
    ordered=sorted(t for t,_ in samples)
    n=len(ordered)
    return {"requests":n,"errors":sum(not ok for _,ok in samples),
            "p50_ms":median(ordered),"p95_ms":ordered[math.ceil(.95*n)-1],
            "max_ms":ordered[-1],"requests_per_second":n/elapsed if elapsed>0 else None}

def benchmark(*,port=8000,rounds=10,workers=1,max_seconds=30,pause_ms=0):
    _integer(port,1024,65535)
    _integer(rounds,1,200)
    _integer(workers,1,4)
    _integer(max_seconds,1,120)
    _integer(pause_ms,0,1000)
    hw=resources.probe()
    cap=min(4,resources.plan(hw)["cpu_workers_cap"])
    if workers>cap:
        raise ValueError("Requested concurrency exceeds local resource policy")
    samples={name:[] for name in CASES}
    start=perf_counter()
    deadline=start+max_seconds
    # Admit at most one small batch at a time. Deadline checked between batches,
    # not a hard wall-clock stop for sockets or a hung local process.
    pending=[name for _ in range(rounds) for name in CASES]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for offset in range(0,len(pending),workers):
            if perf_counter()>=deadline:
                break
            batch=pending[offset:offset+workers]
            for name,result in zip(batch,pool.map(lambda k:request_case(port,k),batch)):
                samples[name].append(result)
            if pause_ms and offset+workers<len(pending):
                sleep(min(pause_ms/1000,max(0,deadline-perf_counter())))
    elapsed=perf_counter()-start
    results={k:summarize(v,elapsed) for k,v in samples.items()}
    completed=sum(len(v) for v in samples.values())
    return {"scope":"loopback_http_synthetic","workers":workers,"worker_cap":cap,
            "requested":len(pending),"completed":completed,"elapsed_seconds":elapsed,
            "complete":completed==len(pending),"total_errors":sum(v["errors"] for v in results.values()),
            "workloads":results,"system":hw.system,"architecture":hw.architecture,
            "rss_measured":False,"gpu_measured":False,"hard_deadline":False,
            "latency_includes_connection_setup":True}

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=8000)
    parser.add_argument("--rounds",type=int,default=10)
    parser.add_argument("--workers",type=int,default=1)
    parser.add_argument("--max-seconds",type=int,default=30)
    parser.add_argument("--pause-ms",type=int,default=0)
    parser.add_argument("--max-p95-ms",type=float)
    args=parser.parse_args(argv)
    if args.max_p95_ms is not None and (not math.isfinite(args.max_p95_ms) or args.max_p95_ms<=0):
        parser.error("Invalid p95 limit")
    try:
        r=benchmark(port=args.port,rounds=args.rounds,workers=args.workers,
                    max_seconds=args.max_seconds,pause_ms=args.pause_ms)
    except ValueError as exc:
        parser.error(str(exc))
    r["p95_limit_ms"]=args.max_p95_ms
    r["passed"]=r["complete"] and r["total_errors"]==0 and (
        args.max_p95_ms is None or all(v["p95_ms"] is not None and v["p95_ms"]<=args.max_p95_ms
                                       for v in r["workloads"].values()))
    print(json.dumps(r,indent=2,sort_keys=True,allow_nan=False))
    return 0 if r["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
