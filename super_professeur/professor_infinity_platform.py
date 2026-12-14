"""T. INFINITY 198: portable loopback-only teaching atelier launcher.

The browser interface requires a local Python server. Android means a
compatible Python runtime such as Termux, not a native Android APK.
No network downloads, shell commands, model loads or remote server allocation.
"""
import argparse
from importlib import import_module
import json
import sys

from . import professor_infinity_resources as resources
from .professor_infinity_local_guard import LocalOriginGuard

PLATFORMS = {"Android", "Windows", "Linux", "Darwin"}
REQUIRED_ROUTES = {"/", "/workspace", "/health", "/workspace/calculate",
                   "/workspace/offline/status", "/workspace/offline/export",
                   "/workspace/offline/restore", "/workspace/resources", "/workspace/compute/tasks"}

def preflight():
    hardware = resources.probe()
    supported = hardware.system in PLATFORMS
    python_ok = sys.version_info >= (3, 11)
    missing = []
    for name in ("fastapi", "uvicorn"):
        try:
            import_module(name)
        except ImportError:
            missing.append(name)
    return {"system": hardware.system, "architecture": hardware.architecture,
            "python_version": ".".join(map(str, sys.version_info[:3])),
            "platform_targeted": supported, "python_supported": python_ok,
            "missing_dependencies": missing,
            "ready_to_try": supported and python_ok and not missing,
            "hardware_policy": resources.plan(hardware),
            "native_package_validated": False,
            "physical_device_validated": False}

def make_app(*, port=8000):
    # The portable launcher is intentionally offline-only.
    module = import_module(".logos_omega_teaching_api", __package__)
    app = module.create_app(offline=True)
    paths = {route.path for route in app.routes}
    if not REQUIRED_ROUTES <= paths:
        raise RuntimeError("Required atelier routes missing")
    app.add_middleware(LocalOriginGuard,port=port)
    return app

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true",
                        help="Start the local atelier instead of just checking")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if not 1024 <= args.port <= 65535:
        parser.error("Port must be between 1024 and 65535")
    result = preflight()
    if not result["ready_to_try"]:
        print(json.dumps(result, indent=2, sort_keys=True))
        return 1
    try:
        app = make_app(port=args.port)
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        result["ready_to_try"] = False
        result["app_constructed"] = False
        result["failure_type"] = type(exc).__name__
        print(json.dumps(result, indent=2, sort_keys=True))
        return 1
    result["app_constructed"] = True
    result["offline_mode"] = True
    result["local_url"] = f"http://127.0.0.1:{args.port}/workspace"
    print(json.dumps(result, indent=2, sort_keys=True), flush=True)
    if args.serve:
        uvicorn = import_module("uvicorn")
        uvicorn.run(app, host="127.0.0.1", port=args.port,
                    workers=1, reload=False, proxy_headers=False,
                    access_log=False)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
