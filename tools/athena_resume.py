"""Offline plan for a stopped A40 pod, or live device check inside it.

python tools/athena_resume.py plan POD_ID < pod-v2.json
python tools/athena_resume.py device

No HTTP calls or credentials. The plan is NOT an allocation or authorization.
Only a separately approved controller can send the mutation, set stopAt on
the running pod, then check the live snapshot with athena_gpu_gate.py live
and run the device check. Stop immediately on any failed check.
"""
import argparse
import json
import sys

if __package__:
    from .athena_gpu_gate import check
else:
    from athena_gpu_gate import check


def plan(pod, expected_id):
    if not isinstance(pod, dict) or not isinstance(expected_id, str) or not expected_id.isalnum():
        raise ValueError("invalid input")
    if pod.get("id") != expected_id or pod.get("status") != "EXITED":
        raise ValueError("wrong pod or state")
    if pod.get("dataCenterId") != "EU-SE-1" or pod.get("cloud") != "SECURE":
        raise ValueError("unexpected location")
    mounts = pod.get("mounts")
    disk = mounts.get("persistent") if isinstance(mounts, dict) else None
    if not isinstance(disk, dict) or disk.get("path") != "/workspace" or disk.get("size") != 100:
        raise ValueError("unexpected persistent disk")
    gpu = pod.get("gpu")
    if not isinstance(gpu, dict) or type(gpu.get("count")) is not int or gpu["count"] not in (0, 1):
        raise ValueError("unknown GPU configuration")
    # Check the proposed configuration separately. Never change the real snapshot.
    proposed = dict(pod, gpu=dict(gpu, count=1))
    if check(proposed, "before", None) != "eligible":
        raise ValueError("incompatible GPU or restart policy")
    return {
        "launch_authorized": False, "current_count": gpu["count"],
        "requested_count": 1, "max_session_seconds": 1800,
        "graphql": {"query": 'mutation { podResume(input: { podId: "' + expected_id +
                    '", gpuCount: 1 }) { id desiredStatus } }'},
    }


def device(cuda):
    if not cuda.is_available() or cuda.device_count() != 1:
        raise ValueError("need exactly one CUDA device")
    name = cuda.get_device_name(0)
    if name != "NVIDIA A40" or not cuda.is_bf16_supported(including_emulation=False):
        raise ValueError("expected A40 with native BF16")
    free, total = cuda.mem_get_info(0)
    if not 20 * 1024**3 <= free <= total:
        raise ValueError("insufficient or inconsistent free VRAM")
    return {"device": name, "free_bytes": free, "native_bf16": True,
            "training_authorized": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("plan").add_argument("pod_id")
    commands.add_parser("device")
    args = parser.parse_args()
    try:
        if args.mode == "plan":
            result = plan(json.load(sys.stdin), args.pod_id)
        else:
            import torch
            result = device(torch.cuda)
    except (ImportError, ValueError, RuntimeError, TypeError) as error:
        parser.exit(2, "Blocked: " + str(error) + "\n")
    print(json.dumps(result))
