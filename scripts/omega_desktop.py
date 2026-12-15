"""Loopback-only desktop candidate launcher, with isolated installation self-test."""
import argparse
import json
import tempfile
import threading
import time
import webbrowser
from pathlib import Path
import uvicorn
from fastapi.testclient import TestClient
from super_professeur.config import Settings
from super_professeur.main import create_app

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test",action="store_true")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--port",type=int,default=8000)
    parser.add_argument("--database",default=str(Path.home()/".super-professeur"/"workspace.sqlite"))
    args=parser.parse_args()
    if not 1024<=args.port<=65535:parser.error("Port outside bounds")
    if args.self_test:
        with tempfile.TemporaryDirectory(prefix="omega-desktop-") as tmp:
            with TestClient(create_app(Settings(database=str(Path(tmp)/"test.sqlite")))) as c:
                assert c.get("/ready").status_code==200
                assert c.get("/atelier").status_code==200
                assert "workspaceRequest" in c.get("/atelier/app.js").text
                assert "drawMesh" in c.get("/atelier/app.js").text
                u={"username":"desktoptest","password":"temporary-test-password"}
                assert c.post("/auth/register",json=u).status_code==201
                h={"Authorization":"Bearer "+c.post("/auth/login",json=u).json()["access_token"]}
                r=c.post("/v3/omega/workspace/spreadsheet",json={"grid":[["2","3","=A1+B1"]]},headers=h)
                assert r.status_code==200 and r.json()["values"]==[["2","3","5"]]
                assert c.get("/v3/aegis/vault/status",headers=h).json()["configured"] is False
                mesh=c.post("/v3/cosmos/extreme/stepped-prism",json={"length":"4","height":"3","step_length":"2","step_height":"1","depth":"5","density":"1000"},headers=h)
                assert mesh.status_code==200 and mesh.json()["volume_mm3"]=="40"
                assert c.post("/auth/logout",json={},headers=h).status_code==200
        print(json.dumps({"desktop_self_test":"passed","native_installer":False,"publication_authorized":False}))
        return
    print("Atelier local : http://127.0.0.1:"+str(args.port)+"/atelier")
    config=uvicorn.Config(create_app(Settings(database=args.database)),host="127.0.0.1",port=args.port,access_log=False,loop="asyncio",http="h11",ws="none")
    server=uvicorn.Server(config)
    def open_when_started():
        deadline=time.monotonic()+15
        while not server.started and not server.should_exit and time.monotonic()<deadline:
            time.sleep(.1)
        if server.started and not server.should_exit:
            try:webbrowser.open("http://127.0.0.1:"+str(args.port)+"/atelier")
            except Exception:pass
    if not args.no_browser:
        threading.Thread(target=open_when_started,daemon=True).start()
    server.run()
if __name__=="__main__":main()
