"""RC5: actual loopback TCP smoke tests; no external service or model.

Run on the target Python/OS. This is not native installer or physical device
certification. A prebound ephemeral socket avoids a port allocation race.
"""
from contextlib import contextmanager
import gzip
import http.client
import json
import socket
import threading
import time

import uvicorn

from super_professeur.professor_infinity_platform import make_app
from super_professeur.professor_infinity_http_benchmark import benchmark


@contextmanager
def running_atelier():
    sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1",0))
        sock.listen(32)
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(
            make_app(port=port),host="127.0.0.1",port=port,
            log_level="error",access_log=False,proxy_headers=False,
            timeout_graceful_shutdown=3))
        thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        try:
            deadline=time.monotonic()+15
            while not server.started and thread.is_alive() and time.monotonic()<deadline:
                time.sleep(.05)
            assert server.started, "Local atelier failed to start"
            yield port
        finally:
            server.should_exit=True
            thread.join(10)
            assert not thread.is_alive(), "Local atelier failed to stop"
    finally:
        sock.close()


def request(port,path,body=None,headers=None):
    connection=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
    try:
        h={"Accept-Encoding":"identity"}
        if body is not None:
            h["Content-Type"]="application/json"
        h.update(headers or {})
        connection.request("GET" if body is None else "POST",path,
                           body=None if body is None else json.dumps(body),headers=h)
        response=connection.getresponse()
        raw=response.read(2*1024*1024+1)
        assert len(raw)<=2*1024*1024
        return response.status,dict((k.lower(),v) for k,v in response.getheaders()),raw
    finally:
        connection.close()


def test_native_runtime_http_restart_and_security():
    for _ in range(2):
        with running_atelier() as port:
            status,_,raw=request(port,"/health")
            assert status==200 and json.loads(raw)["status"]=="ready"
            status,_,raw=request(port,"/workspace/offline/status")
            assert status==200 and json.loads(raw)["offline_mode"] is True
            status,_,raw=request(port,"/workspace/resources")
            assert status==200 and json.loads(raw)["policy"]["advisory_only"] is True
            status,_,raw=request(port,"/workspace/calculate",
                                 {"left":"3/4","operation":"add","right":"1/6"})
            assert status==200 and json.loads(raw)["value"]=="11/12"
            status,_,_=request(port,"/workspace/calculate",
                               {"left":"1","operation":"add","right":"2"},
                               {"Origin":"https://foreign.invalid"})
            assert status==403
            status,_,_=request(port,"/health",headers={"Host":"foreign.invalid"})
            assert status==400


def test_native_runtime_assets_and_backup():
    with running_atelier() as port:
        status,headers,raw=request(port,"/workspace",headers={"Accept-Encoding":"gzip"})
        assert status==200 and headers["content-encoding"]=="gzip"
        assert b"SUPER PROFESSEUR" in gzip.decompress(raw)
        assert "content-security-policy" in headers
        data={"research":{"hypothesis":"Test local","prediction":"P",
                          "sources":[],"evidence":[],"experiments":[]}}
        status,_,raw=request(port,"/workspace/offline/export",{"data":data})
        assert status==200
        status,_,restored=request(port,"/workspace/offline/restore",{"snapshot":raw.decode()})
        assert status==200 and json.loads(restored)["data"]==data
        status,_,_=request(port,"/workspace/offline/restore",{"snapshot":"bad"})
        assert status==422


def test_native_runtime_bounded_http_benchmark():
    with running_atelier() as port:
        result=benchmark(port=port,rounds=2,workers=1,max_seconds=30)
        assert result["complete"] and result["completed"]==6
        assert result["total_errors"]==0
