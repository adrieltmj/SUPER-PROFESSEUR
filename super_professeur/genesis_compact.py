"""Compact, recomputed GENESIS reports for bounded HTTP requests."""
from .genesis_design import design,register,compare,reproduction

def compact_register(inputs,design_sha256,temperature_differences,tolerance="0"):
    if not isinstance(inputs,dict):raise ValueError("Design inputs required")
    try:d=design(**inputs)
    except TypeError as exc:raise ValueError("Invalid design inputs") from exc
    if d["report_sha256"]!=design_sha256:raise ValueError("Design fingerprint mismatch")
    reg=register(d,temperature_differences,tolerance)
    return {"inputs":d["inputs"],"design_sha256":d["report_sha256"],"temperature_differences":reg["temperature_differences"],
            "tolerance":reg["tolerance"],"predictions_W":reg["predictions_W"],"commitment_sha256":reg["commitment_sha256"],
            "independent_timestamp_verified":False}
def expand(compact):
    if not isinstance(compact,dict):raise ValueError("Compact registration required")
    try:c=compact_register(compact["inputs"],compact["design_sha256"],compact["temperature_differences"],compact["tolerance"])
    except KeyError as exc:raise ValueError("Missing compact registration fields") from exc
    if c!=compact:raise ValueError("Compact registration mismatch")
    return register(design(**c["inputs"]),c["temperature_differences"],c["tolerance"])
def compact_compare(registration,observations):
    return compare(expand(registration),observations)
def compact_reproduce(registration,observations,comparison_sha256,external_predictions,reviewer):
    reg=expand(registration);r=compare(reg,observations)
    if r["report_sha256"]!=comparison_sha256:raise ValueError("Comparison fingerprint mismatch")
    return reproduction(reg,r,external_predictions,reviewer)
