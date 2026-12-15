"""Local experimental artifact registry. Selection is not deployment or certification."""
import argparse
import json
import re
import shutil
import sqlite3
import time
from pathlib import Path
from .science import digest,canonical
from .sapiens_gpu_training import configuration,MODELS,verify_checkpoint,file_hash
from .sapiens_continual import retention
from .sapiens_curriculum import generate,validate

MAX_REPORT=4*1024*1024
MAX_ADAPTER=256*1024*1024

def read_report(path):
    with Path(path).open("rb") as f:
        raw=f.read(MAX_REPORT+1)
    if len(raw)>MAX_REPORT:
        raise ValueError("Report exceeds limit")
    return json.loads(raw)

def inspect_run(root):
    root=Path(root)
    report=read_report(root/"report.json")
    run=report["run"]
    cfg=run["configuration"]
    profile=next((p for p,(m,r) in MODELS.items() if (m,r)==(cfg["model"],cfg["revision"])),None)
    if profile is None or cfg!=configuration(profile,cfg["mode"],cfg["epochs"],cfg["batch"],cfg["seed"]):
        raise ValueError("Unrecognized training configuration")
    if type(cfg["seed"]) is not int:
        raise ValueError("Invalid seed")
    if run!=read_report(root/"run.json"):
        raise ValueError("Run metadata mismatch")
    if run["source_corpus_sha256"]!=validate(generate())["corpus_sha256"]:
        raise ValueError("Source corpus mismatch")
    if run["before_sha256"]!=digest(report["before"]):
        raise ValueError("Baseline mismatch")
    if report["replay"]["replay_sha256"]!=run["replay_sha256"]:
        raise ValueError("Replay mismatch")
    path=root/f'epoch-{cfg["epochs"]:02d}'
    for name in ("adapter_config.json","adapter_model.safetensors","manifest.json"):
        p=path/name
        if p.is_symlink() or not p.is_file() or p.stat().st_size>MAX_ADAPTER:
            raise ValueError("Invalid artifact")
    manifest=verify_checkpoint(path,cfg,run["replay_sha256"],run["environment"])
    if manifest["losses"]!=report["losses"] or report["training_steps_recorded"]!=len(manifest["losses"]) or not manifest["losses"]:
        raise ValueError("Loss history mismatch")
    quality=retention(report["before"],report["after"])
    if quality!=report["quality"]:
        raise ValueError("Reported quality mismatch")
    return {"run":run,"checkpoint":manifest,"quality":quality,
            "report_sha256":file_hash(root/"report.json"),"status":"experimental_pass" if quality["internal_gate_passed"] else "experimental_failed",
            "external_validation":False,"deployment_allowed":False},path

class Registry:
    def __init__(self,root):
        self.root=Path(root)
        self.root.mkdir(parents=True,exist_ok=True)
        self.artifacts=self.root/"artifacts"
        self.artifacts.mkdir(exist_ok=True)
        self.db=self.root/"registry.sqlite3"
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS models (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS selections (seq INTEGER PRIMARY KEY, id TEXT NOT NULL REFERENCES models(id), created INTEGER NOT NULL)")
    def connect(self):
        from contextlib import closing,contextmanager
        @contextmanager
        def connection():
            with closing(sqlite3.connect(self.db,timeout=5)) as db:
                db.execute("PRAGMA foreign_keys=ON")
                with db:
                    yield db
        return connection()

    def register(self,source):
        data,path=inspect_run(source)
        ident=digest(data)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM models WHERE id=?",(ident,)).fetchone():
                self._verify(db,ident)
                return ident
            if db.execute("SELECT count(*) FROM models").fetchone()[0]>=50:
                raise ValueError("Registry capacity reached")
            import tempfile
            dest=self.artifacts/ident
            if dest.exists():
                raise ValueError("Orphan artifact directory requires operator inspection")
            with tempfile.TemporaryDirectory(dir=self.artifacts,prefix=".stage-") as temp:
                stage=Path(temp)/"artifact"
                stage.mkdir()
                for name in ("adapter_config.json","adapter_model.safetensors"):
                    shutil.copyfile(path/name,stage/name)
                    if file_hash(stage/name)!=data["checkpoint"]["files"][name]:
                        raise ValueError("Copied artifact checksum mismatch")
                stage.rename(dest)
            try:
                db.execute("INSERT INTO models VALUES(?,?)",(ident,canonical(data)))
            except Exception:
                shutil.rmtree(dest)
                raise
        return ident

    def _verify(self,db,ident):
        if not isinstance(ident,str) or not re.fullmatch(r"[0-9a-f]{64}",ident):
            raise ValueError("Invalid model ID")
        row=db.execute("SELECT payload FROM models WHERE id=?",(ident,)).fetchone()
        if row is None:
            raise LookupError("Model unavailable")
        data=json.loads(row[0])
        if digest(data)!=ident:
            raise RuntimeError("Registry integrity mismatch")
        for name,sha in data["checkpoint"]["files"].items():
            p=self.artifacts/ident/name
            if p.is_symlink() or file_hash(p)!=sha:
                raise RuntimeError("Stored adapter integrity mismatch")
        return data

    def select(self,ident):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            data=self._verify(db,ident)
            if data["status"]!="experimental_pass":
                raise ValueError("Internal gate failed")
            db.execute("INSERT INTO selections(id,created) VALUES(?,?)",(ident,int(time.time())))
        return {"id":ident,"scope":"local_experimental_selection","deployment_allowed":False}

    def rollback(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows=db.execute("SELECT id FROM selections ORDER BY seq DESC LIMIT 2").fetchall()
            if len(rows)<2:
                raise ValueError("No previous selection")
            ident=rows[1][0]
            data=self._verify(db,ident)
            if data["status"]!="experimental_pass":
                raise ValueError("Previous model failed gate")
            db.execute("INSERT INTO selections(id,created) VALUES(?,?)",(ident,int(time.time())))
        return {"id":ident,"scope":"local_experimental_selection","deployment_allowed":False}

    def list(self):
        with self.connect() as db:
            ids=[r[0] for r in db.execute("SELECT id FROM models ORDER BY id")]
            selected=db.execute("SELECT id FROM selections ORDER BY seq DESC LIMIT 1").fetchone()
            return {"selected":selected[0] if selected else None,"models":[{"id":i,"status":self._verify(db,i)["status"]} for i in ids],"deployment_allowed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--registry",required=True,type=Path)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("register").add_argument("source",type=Path)
    sub.add_parser("select").add_argument("id")
    sub.add_parser("rollback")
    sub.add_parser("list")
    a=p.parse_args()
    r=Registry(a.registry)
    try:
        if a.action=="register":
            result={"id":r.register(a.source)}
        elif a.action=="select":
            result=r.select(a.id)
        elif a.action=="rollback":
            result=r.rollback()
        else:
            result=r.list()
    except (ValueError,LookupError,OSError,RuntimeError,KeyError,TypeError) as exc:
        p.exit(2,str(exc)+"\n")
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
