"""Private, resumable, read-only backup transfer to the operator's Termux home.

Uses the authenticated RunPod exec API; no public URL, SSH port, third-party
storage or model upload. A paid start requires the existing native stop lease.
"""
import argparse
import base64
from decimal import Decimal, InvalidOperation
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import time
from urllib.error import HTTPError

from .runpod_g6_operator import POD, NAME, MINUTES, policy
from .runpod_guard import api, start_guarded, deadline, MAX_COMPUTE
from .runpod_operator import ready, remote, stop_with_retry
from .runpod_diagnostic_operator import read_retry

ARCHIVE = "/workspace/logos-v3-backup-20261214/logos-v3.zip"
SIZE = 118416619
SHA = "5aafad77dacbfd6b6e77604a90810bf3aed85721b74adaf755e2cfee35e01b93"
CHUNK = 512 * 1024


def sha256_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_file(path):
    return (path.is_file() and not path.is_symlink()
            and path.stat().st_size == SIZE and sha256_file(path) == SHA)


def prepare(directory):
    directory = Path(directory)
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or not directory.is_dir() or stat.S_IMODE(directory.stat().st_mode) & 0o077:
        raise ValueError("Use a private directory with mode 0700")
    final = directory / "logos-v3.zip"
    part = directory / "logos-v3.zip.part"
    if final.exists() or final.is_symlink():
        if verify_file(final):
            return final, part, SIZE
        raise ValueError("Existing final file is invalid; do not overwrite")
    if part.is_symlink() or (part.exists() and not part.is_file()):
        raise ValueError("Invalid partial file")
    offset = part.stat().st_size if part.exists() else 0
    if offset > SIZE:
        raise ValueError("Invalid partial size")
    if shutil.disk_usage(directory).free < SIZE - offset + 10 * 1024 * 1024:
        raise ValueError("Insufficient local space")
    return final, part, offset


def finalize_local(final, part):
    """Verify before publishing; Android may not expose os.link."""
    if verify_file(final):
        return final
    if not verify_file(part):
        raise ValueError("Full SHA-256 mismatch; partial file retained for inspection")
    link = getattr(os, "link", None)
    if link is not None:
        link(part, final)
    else:
        # Exclusive creation prevents overwrite; keep original until verified.
        if shutil.disk_usage(final.parent).free < SIZE + 10 * 1024 * 1024:
            raise ValueError("Insufficient local space for verified Android copy")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        fd = os.open(final, flags, 0o600)
        try:
            with os.fdopen(fd, "wb") as dest, part.open("rb") as src:
                shutil.copyfileobj(src, dest, 1024 * 1024)
                dest.flush()
                os.fsync(dest.fileno())
            if not verify_file(final):
                raise ValueError("Copied archive failed verification")
        except BaseException:
            final.unlink()
            raise
    part.unlink()
    return final


def transfer(read, final, part, offset, until):
    """Read fixed offsets; persist partial progress; never overwrite final file."""
    check = "import hashlib,os,sys; p=sys.argv[1]; f=open(p,'rb'); h=hashlib.sha256(); [h.update(b) for b in iter(lambda:f.read(1048576),b'')]; print(os.path.getsize(p),h.hexdigest())"
    if read(["python","-c",check,ARCHIVE]).split() != [str(SIZE),SHA]:
        raise ValueError("Remote archive identity mismatch")
    code = "import base64,sys; f=open(sys.argv[1],'rb'); f.seek(int(sys.argv[2])); print(base64.b64encode(f.read(int(sys.argv[3]))).decode('ascii'))"
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW
    with os.fdopen(os.open(part, flags, 0o600), "ab") as f:
        if os.fstat(f.fileno()).st_size != offset:
            raise ValueError("Partial file changed")
        while offset < SIZE:
            if time.monotonic() + 45 >= until:
                raise RuntimeError("Lease nearly finished; partial copy retained")
            n = min(CHUNK, SIZE-offset)
            block = base64.b64decode(read(["python","-c",code,ARCHIVE,str(offset),str(n)]).strip(), validate=True)
            if len(block) != n:
                raise ValueError("Incomplete chunk; partial copy retained")
            f.write(block)
            f.flush()
            os.fsync(f.fileno())
            offset += n
            if offset % (10 * CHUNK) == 0 or offset == SIZE:
                print(f"Private transfer: {offset}/{SIZE} bytes", flush=True)
    return finalize_local(final, part)



def provider_error(exc):
    """Only show bounded provider error text, never authorization credentials."""
    try:
        raw = exc.read(4096).decode("utf-8", errors="replace")
        payload = json.loads(raw)
        if isinstance(payload, dict):
            raw = " | ".join(str(payload[k]) for k in ("message", "error", "detail", "code") if k in payload) or "No provider detail"
        else:
            raw = "No structured provider detail"
    except (ValueError, OSError):
        raw = "No readable provider detail"
    key = os.environ.get("RUNPOD_API_KEY")
    if key:
        raw = raw.replace(key, "[redacted]")
    raw = " ".join(raw.split())[:1000]
    return f"RunPod HTTP {exc.code}: {raw}; no automatic restart"



def cpu_policy(pod, minutes, *, running=False):
    """Only the same retained zero-GPU allocation, at the observed CPU tariff."""
    deadline(minutes)
    if pod.get("id") != POD or pod.get("name") != NAME:
        raise ValueError("Unexpected retained pod")
    if pod.get("locked") is not False or pod.get("status") not in (("RUNNING", "PROVISIONING") if running else ("EXITED",)):
        raise ValueError("Unexpected CPU pod state")
    mount = (pod.get("mounts") or {}).get("persistent") or {}
    gpu = pod.get("gpu") or {}
    if mount.get("path") != "/workspace" or mount.get("size") != 100 or gpu.get("id") != "NVIDIA A40" or type(gpu.get("count")) is not int or gpu["count"] != 0:
        raise ValueError("Expected retained 100 GB zero-GPU allocation")
    try:
        rate = Decimal(str(pod["cost"]))
    except (KeyError, InvalidOperation):
        raise ValueError("Unknown CPU price") from None
    if not rate.is_finite() or not 0 < rate <= Decimal("0.295") or rate * (minutes+2)/60 > MAX_COMPUTE:
        raise ValueError("CPU price exceeds authorization")


def execute(directory, *, cpu_only=False):
    final, part, offset = prepare(directory)
    if verify_file(final):
        print("Local archive already verified:", final)
        return final
    if offset == SIZE:
        return finalize_local(final, part)
    selected_policy = cpu_policy if cpu_only else policy
    selected_policy(api(POD), MINUTES)
    call = partial(remote, pod_id=POD)
    until = time.monotonic() + (MINUTES-2)*60
    try:
        try:
            lease = start_guarded(POD, MINUTES, policy=selected_policy)
        except HTTPError as exc:
            raise RuntimeError(provider_error(exc)) from None
        if cpu_only:
            cpu_policy(api(POD), MINUTES, running=True)
        print("Native stop lease:", lease["stopAt"], flush=True)
        read = partial(read_retry, call, until=until)
        ready(min(until,time.monotonic()+120), call=read)
        result = transfer(read, final, part, offset, until)
        print("Verified private archive:", result, "SHA-256:", SHA, flush=True)
        return result
    finally:
        stop_with_retry(POD)
        print("EXITED verified", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-paid-start", action="store_true")
    p.add_argument("--finalize-only", action="store_true", help="Verify and finish existing local archive without API or paid start")
    p.add_argument("--cpu-only", action="store_true", help="Require retained zero-GPU allocation and CPU price")
    args = p.parse_args()
    directory = Path.home() / "logos-private-backup"
    final, part, offset = prepare(directory)
    if verify_file(final):
        print("Local archive already verified:", final, SHA)
        return
    if args.finalize_only and args.confirm_paid_start:
        p.error("Local finalization cannot authorize paid start")
    if args.finalize_only or offset == SIZE:
        result = finalize_local(final, part)
        print("Verified private archive:", result, "SHA-256:", SHA, flush=True)
        return
    (cpu_policy if args.cpu_only else policy)(api(POD), MINUTES)
    print(f"Preflight passed; {offset}/{SIZE} bytes locally; private destination {final}")
    if args.confirm_paid_start:
        execute(directory, cpu_only=args.cpu_only)
    else:
        print("Preflight only; GPU remains stopped")


if __name__ == "__main__":
    main()
