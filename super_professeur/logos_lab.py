"""Offline LOGOS workbench. JSON stays local. No remote service or training."""
import argparse
import json
import os
from pathlib import Path

from . import logos_candidate as candidate


def run(args):
    action = args.action
    if action in ("start", "advance", "status", "pause", "resume", "stop"):
        from . import logos_session as session
        if action == "start":
            return session.start(args.db, args.question, calls=args.calls, seconds=args.seconds)
        if action == "advance":
            return session.advance(args.db, candidate.read_json(args.input)["steps"],
                                   allow_execution=args.allow_execution)
        if action == "status":
            return session.status(args.db)
        return session.control(args.db, action)
    if action == "restore":
        return candidate.restore_v3(args.archive, args.parent)
    if action == "inspect":
        report = candidate.inventory(args.base)
        if args.qwen3:
            from .logos_qwen3 import check_reference
            report.update(check_reference(report))
        return report
    if action == "verify":
        return candidate.verify(args.base, candidate.read_json(args.reference))
    if action == "diagnose":
        from .logos_paired import run_verified
        return run_verified(args.base, candidate.read_json(args.reference), seed=args.seed,
                            count=args.count, seconds=args.seconds, device=args.device,
                            allow_inference=args.allow_inference)
    if action == "profile":
        from .logos_qwen3 import architecture_report
        return architecture_report()
    if action == "cost":
        return candidate.resources(args.parameters, tokens=args.tokens,
                    tokens_per_second=args.throughput, hourly_price=args.price)
    if action == "audit":
        from .logos_corpus_audit import audit_bundle
        return audit_bundle(args.archive, candidate.read_json(args.official))
    if action == "view":
        from .logos_view import render
        study = candidate.read_json(args.dossier) if args.dossier else None
        return render(args.roadmap, study, args.commitment)
    if action == "progress":
        from .logos_progress import progress
        return progress(args.roadmap, args.evidence)
    if action == "study":
        from .logos_inquiry import freeze
        return freeze(**candidate.read_json(args.input))
    if action == "evaluate":
        from .logos_inquiry import evaluate
        return evaluate(candidate.read_json(args.protocol),
                        candidate.read_json(args.input)["observations"], args.commitment)
    if action == "replay":
        from .logos_inquiry import replay
        return replay(candidate.read_json(args.input), args.commitment)
    if action == "split":
        from .logos_corpus_audit import split_candidates
        return split_candidates(candidate.read_json(args.input, 64000000)["records"])
    if action == "review":
        from .logos_assessment import review
        return review(**candidate.read_json(args.input))
    if action == "exam":
        from .logos_assessment import exam
        return exam(**candidate.read_json(args.input))
    if action == "transfer":
        from .logos_assessment import transfer
        return transfer(candidate.read_json(args.input)["pairs"])
    raise ValueError("unknown action")


def main():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="new private output file, defaults to stdout")
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("start", "advance", "status", "pause", "resume", "stop"):
        p = sub.add_parser(action)
        p.add_argument("db")
        if action == "start":
            p.add_argument("question")
            p.add_argument("--calls", type=int, required=True)
            p.add_argument("--seconds", type=int, required=True)
        if action == "advance":
            p.add_argument("input")
            p.add_argument("--allow-execution", action="store_true", required=True)
    p = sub.add_parser("restore")
    p.add_argument("archive")
    p.add_argument("parent")
    p = sub.add_parser("inspect")
    p.add_argument("base")
    p.add_argument("--qwen3", action="store_true")
    for action in ("verify", "diagnose"):
        p = sub.add_parser(action)
        p.add_argument("base")
        p.add_argument("reference")
    p.add_argument("--allow-inference", action="store_true", required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    p.add_argument("--seconds", type=int, default=600)
    p.add_argument("--count", type=int, default=6)
    sub.add_parser("profile")
    p = sub.add_parser("cost")
    p.add_argument("parameters", type=int)
    p.add_argument("--tokens", type=int)
    p.add_argument("--throughput", type=float)
    p.add_argument("--price", type=float)
    p = sub.add_parser("audit")
    p.add_argument("archive")
    p.add_argument("official")
    p = sub.add_parser("view")
    p.add_argument("--dossier")
    p.add_argument("--commitment")
    p.add_argument("--roadmap", default="docs/ROADMAP.md")
    p = sub.add_parser("progress")
    p.add_argument("--roadmap", default="docs/ROADMAP.md")
    p.add_argument("--evidence")
    for action in ("study", "split", "exam", "review", "transfer", "replay", "evaluate"):
        p = sub.add_parser(action)
        p.add_argument("input")
        if action in ("evaluate", "replay"):
            p.add_argument("commitment")
    p.add_argument("protocol")
    args = parser.parse_args()
    if args.output and (args.output.exists() or args.output.is_symlink()):
        parser.error("output already exists")
    result = run(args)
    data = result if args.action == "view" else json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)
    if args.output:
        fd = os.open(args.output, os.O_CREAT | os.O_WRONLY | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data + "\n")
    else:
        print(data)


if __name__ == "__main__":
    main()
