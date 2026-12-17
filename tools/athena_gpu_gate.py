"""Read a RunPod v2 pod JSON snapshot from stdin. Never start a resource.

Exit 0 means configuration eligible for a separate authorized attempt only.
A running pod still needs live CUDA, BF16 and free memory checks.
No credentials, raw payloads or private identifiers are logged.
"""
from datetime import datetime, timedelta, timezone
import json
import sys


def check(pod, phase, now):
    if not isinstance(pod, dict):
        return "invalid_snapshot"
    gpu = pod.get("gpu")
    if not isinstance(gpu, dict) or type(gpu.get("count")) is not int or gpu["count"] != 1:
        return "require_one_gpu"
    if gpu.get("id") != "NVIDIA A40":
        return "unexpected_gpu"
    policy = pod.get("restarts")
    if not isinstance(policy, dict) or policy.get("policy") != "NEVER" or policy.get("terminateOnExit") is not False:
        return "unsafe_restart_policy"
    if phase == "before":
        return "eligible" if pod.get("status") == "EXITED" else "not_stopped"
    if phase != "live" or pod.get("status") != "RUNNING":
        return "not_running"
    try:
        start = datetime.fromisoformat(pod["startedAt"].replace("Z", "+00:00"))
        stop = datetime.fromisoformat(pod["stopAt"].replace("Z", "+00:00"))
        if start <= now < stop <= start + timedelta(minutes=30):
            return "eligible"
    except (TypeError, AttributeError, KeyError, ValueError, OverflowError):
        pass
    return "unsafe_deadline"


if __name__ == "__main__":
    try:
        result = check(json.load(sys.stdin), sys.argv[1], datetime.now(timezone.utc))
    except (IndexError, ValueError):
        result = "invalid_input"
    print(json.dumps({"gate": result, "launch_authorized": False}))
    sys.exit(0 if result == "eligible" else 2)
