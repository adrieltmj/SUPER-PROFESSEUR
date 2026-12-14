"""T. INFINITY 196: reproducible static resource footprint report.

Run python -m super_professeur.professor_infinity_footprint.
This measures asset payloads, not installer size, RAM, or runtime performance.
No build, network, subprocess, or modification of the source tree.
"""
import argparse
import json
from .professor_infinity_assets import asset_sizes

def report():
    assets = asset_sizes()
    raw = sum(row["raw_bytes"] for row in assets.values())
    compressed = sum(row["gzip_bytes"] for row in assets.values())
    return {
        "schema_version": 1,
        "scope": "public_static_ui_assets",
        "assets": assets,
        "total_raw_bytes": raw,
        "total_gzip_bytes": compressed,
        "saved_transport_bytes": raw - compressed,
        "transport_reduction_percent": round(100 * (raw - compressed) / raw, 2) if raw else 0.0,
        "installer_size_measured": False,
        "memory_measured": False,
    }

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-gzip-bytes", type=int, default=None,
                        help="Optional regression budget for all compressed static assets")
    args = parser.parse_args(argv)
    if args.max_gzip_bytes is not None and args.max_gzip_bytes < 1:
        parser.error("maximum gzip bytes must be positive")
    result = report()
    limit = args.max_gzip_bytes
    result["gzip_budget_bytes"] = limit
    result["gzip_budget_passed"] = None if limit is None else result["total_gzip_bytes"] <= limit
    print(json.dumps(result, sort_keys=True, indent=2))
    return 1 if result["gzip_budget_passed"] is False else 0

if __name__ == "__main__":
    raise SystemExit(main())
