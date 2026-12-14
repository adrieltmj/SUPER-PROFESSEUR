"""Operator-side RunPod safety controller. Never stores or prints credentials.
Requires a scoped API key in the operator environment, not in GitHub or a Pod.
"""
import argparse
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import json
import os
import re
from urllib.request import Request, urlopen

BASE = "https://api.runpod.io/v2/pods/"
MAX_MINUTES = 30
MAX_RATE = Decimal("0.59")
MAX_COMPUTE = Decimal("0.32")

def deadline(minutes, now=None):
    if type(minutes) is not int or not 1 <= minutes <= MAX_MINUTES:
        raise ValueError("Invalid pilot duration")
    now = now or datetime.now(timezone.utc)
    if now.utcoffset() is None:
        raise ValueError("Timezone required")
    return (now + timedelta(minutes=minutes)).astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

def check_pod(pod, minutes, *, gpu_id="NVIDIA A40", max_rate=MAX_RATE, max_compute=MAX_COMPUTE):
    deadline(minutes)
    if pod.get("status") != "EXITED" or pod.get("locked") is not False:
        raise ValueError("Pod must be stopped and unlocked")
    if not str(pod.get("name", "")).startswith("SUPER-PROFESSEUR-"):
        raise ValueError("Wrong project")
    gpu = pod.get("gpu") or {}
    if gpu.get("id") != gpu_id or gpu.get("count") != 1:
        raise ValueError("Unexpected GPU")
    try:
        rate = Decimal(str(pod["cost"]))
    except (KeyError, InvalidOperation):
        raise ValueError("Unknown price") from None
    # Extra two minutes account for scheduler stop latency, not a guaranteed cap.
    if not rate.is_finite() or not 0 < rate <= max_rate or rate * (minutes+2)/60 > max_compute:
        raise ValueError("Pilot compute estimate exceeds policy")

def api(pod_id, method="GET", action=None):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", pod_id):
        raise ValueError("Invalid pod id")
    key = os.environ.get("RUNPOD_API_KEY")
    if not key:
        raise RuntimeError("Operator API key required")
    url = BASE + pod_id + ("/action" if action is not None else "")
    data = json.dumps(action).encode() if action is not None else None
    req = Request(url, data=data, method=method,
                  headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urlopen(req, timeout=20) as response:
        return json.load(response)

def stop_verified(pod_id, request=api):
    p = request(pod_id)
    if not str(p.get("name", "")).startswith("SUPER-PROFESSEUR-"):
        raise ValueError("Wrong project; refusing stop")
    if p.get("status") in ("RUNNING", "PROVISIONING"):
        request(pod_id, "POST", {"action": "stop"})
    p = request(pod_id)
    if p.get("status") != "EXITED":
        raise RuntimeError("STOP NOT VERIFIED: inspect RunPod console immediately")
    return p

def start_guarded(pod_id, minutes, request=api, *, policy=check_pod):
    p = request(pod_id)
    policy(p, minutes)
    end = deadline(minutes)
    try:
        request(pod_id, "POST", {"action": "start", "stopAt": end})
        p = request(pod_id)
        actual = p.get("stopAt")
        if not actual or p.get("locked") is not False or p.get("status") not in ("RUNNING","PROVISIONING"):
            raise RuntimeError("Stop lease missing")
        lease = datetime.fromisoformat(actual.replace("Z", "+00:00"))
        if not datetime.now(timezone.utc) < lease <= datetime.fromisoformat(end.replace("Z", "+00:00")):
            raise RuntimeError("Stop lease exceeds requested deadline")
        return {"id": pod_id, "status": p.get("status"), "stopAt": actual}
    except Exception:
        stop_verified(pod_id, request)
        raise

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pod_id")
    parser.add_argument("action", choices=("check","start","stop"))
    parser.add_argument("--minutes", type=int, default=15)
    parser.add_argument("--confirm-paid-start", action="store_true")
    args = parser.parse_args()
    if args.action == "check":
        check_pod(api(args.pod_id), args.minutes)
        print("Preflight passed; pod not started")
    elif args.action == "stop":
        stop_verified(args.pod_id)
        print("EXITED verified")
    else:
        if not args.confirm_paid_start:
            parser.error("Paid start requires explicit confirmation")
        print(json.dumps(start_guarded(args.pod_id, args.minutes)))
if __name__ == "__main__":
    main()
