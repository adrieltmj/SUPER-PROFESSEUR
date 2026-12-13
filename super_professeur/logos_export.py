"""Export the verified offline teacher examples to a fresh local directory."""
import argparse
import hashlib
import json
from pathlib import Path
from .logos_teacher import pack_curriculum, verified_examples

def export(destination):
    root = Path(destination)
    root.mkdir(parents=True, exist_ok=False)
    report = {}
    for split, packet in pack_curriculum().items():
        rows = verified_examples(packet, split)
        lines = []
        for row in rows:
            # No external teacher claim can reach this exporter.
            assert row["training_eligible"] == (split == "train")
            lines.append(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        raw = ("\n".join(lines)+"\n").encode("utf-8")
        (root / (split+".ll1")).write_bytes(packet)
        (root / (split+".jsonl")).write_bytes(raw)
        report[split] = {"rows":len(rows), "jsonl_sha256":hashlib.sha256(raw).hexdigest(),
                         "packet_sha256":hashlib.sha256(packet).hexdigest(),
                         "training_eligible":split=="train"}
    (root/"manifest.json").write_text(json.dumps({"schema":"logos-teacher-v1",
                 "complete":True,"automatic_promotion":False,"splits":report},indent=2),encoding="utf-8")
    return report

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    print(json.dumps(export(args.output),indent=2))
