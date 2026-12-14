"""Retrospective, bounded final-value reader. Not a G7 acceptance metric."""
import re
import unicodedata
from fractions import Fraction

PROTOCOL = "omega-final-value-review-v1"
NUM = r"[+-]?[0-9]{1,32}(?:/[0-9]{1,32}|\.[0-9]{1,32})?"
ATOM = rf"(?:{NUM}|\(\s*{NUM}\s*\))"
ADD = rf"{ATOM}(?:\s*\+\s*{ATOM})+"
UNITS = {"kinetic_energy": r"J|joules?", "ohm_law": r"V|volts?",
         "rectangle_area": r"m²|m\^2|m\^\{2\}|m2|square meters?|square metres?"}
LABELS = {"linear_equation": "x", "mean": "M|mean|moyenne",
          "kinetic_energy": "E", "ohm_law": "U|V", "rectangle_area": "A|S"}
CONCLUSION = (r"(?:donc,\s*)?(?:la valeur exacte(?: de l'énergie| de l'aire du rectangle| de x)? est(?: donc)?|"
              r"la réponse est|réponse(?: finale)?|résultat(?: final)?|the exact value is|final answer|answer)")


def clean(text):
    text = unicodedata.normalize("NFC", text).replace("−", "-").strip()
    if text.endswith("."):
        text = text[:-1].strip()
    for wrapper in ("**", "$$", "$"):
        if text.startswith(wrapper) and text.endswith(wrapper) and len(text)>2*len(wrapper):
            text=text[len(wrapper):-len(wrapper)].strip()
            break
    for mark in (r"\(", r"\)", r"\[", r"\]", r"\left", r"\right"):
        text = text.replace(mark, " ")
    text = re.sub(r"\\(?:dfrac|frac)\{([+-]?[0-9]{1,32})\}\{([0-9]{1,32})\}", r"\1/\2", text)
    text = re.sub(r"\\(?:text|mathrm)\{\s*(J|V|m\^2)\s*\}", r" \1", text)
    text=text.replace(r"\,", " ").replace(r"\ ", " ")
    text=re.sub(r"m\s+\^2", "m^2", text)
    return " ".join(text.split())


def scalar(text, domain):
    text = text.strip()
    labels = LABELS.get(domain)
    if labels:
        text = re.sub(rf"^(?:{labels})\s*=\s*", "", text, flags=re.I)
    unit = UNITS.get(domain)
    if unit:
        match = re.fullmatch(rf"(.+?)\s*(?:{unit})", text, flags=re.I)
        if not match:
            return None
        text = match[1].strip()
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1].strip()
    if text.count(",") == 1 and "." not in text:
        text = text.replace(",", ".")
    try:
        if re.fullmatch(NUM, text):
            return Fraction(text)
        if domain == "fraction_addition":
            m = re.fullmatch(r"([0-9]{1,32})\s+([0-9]{1,32})/([0-9]{1,32})", text)
            if m:
                whole, num, den = map(int, m.groups())
                if 0 < num < den:
                    return Fraction(whole) + Fraction(num, den)
    except (ValueError, ZeroDivisionError):
        pass
    return None


def extract_final(raw, domain):
    """Extract an explicit terminal value only; never inspect the expected answer."""
    if not isinstance(raw, str) or len(raw) > 4096 or not raw.strip():
        return None
    if domain not in {"linear_equation", "mean", "fraction_addition", *UNITS}:
        return None
    lines = [clean(line) for line in raw.splitlines() if line.strip()]
    lines = [line for line in lines if line]
    if not lines:
        return None
    last = lines[-1]
    marker = re.fullmatch(CONCLUSION + r"\s*:?[ \t]*(.+)", last, flags=re.I)
    headed = len(lines) > 1 and re.fullmatch(CONCLUSION + r"\s*:", lines[-2], flags=re.I)
    if marker:
        value = scalar(marker[1], domain)
    elif headed:
        value = scalar(last, domain)
    elif domain == "linear_equation" and re.match(r"^donc,\s*x\s*=", last, flags=re.I):
        value = scalar(re.sub(r"^donc,\s*", "", last, flags=re.I), domain)
    elif len(lines) == 1:
        value = scalar(last, domain)
        if value is None and domain == "fraction_addition":
            parts = [part.strip() for part in last.split("=")]
            if 2 <= len(parts) <= 8 and re.fullmatch(ADD, parts[0]) and all(
                re.fullmatch(rf"(?:{ATOM}|{ADD})", part) for part in parts[1:-1]
            ):
                value = scalar(parts[-1], domain)
    else:
        return None
    if value is None:
        return None
    # Refuse contradictory explicit conclusions, even when the last looks valid.
    for line in lines[:-1]:
        prior = re.fullmatch(CONCLUSION + r"\s*:?[ \t]*(.+)", line, flags=re.I)
        if prior:
            other = scalar(prior[1], domain)
            if other is not None and other != value:
                return None
    return value


def review_audit(audit):
    """Extend the archived tolerant score on unresolved rows only; keep old scores."""
    if audit.get("protocol") != "omega-internal-error-audit-v1" or audit.get("mode") != "internal_diagnostic" or audit.get("cases") != 120:
        raise ValueError("Expected internal 120-case audit")
    cases = audit["review_cases"]
    if len({r["id"] for r in cases}) != len(cases):
        raise ValueError("Duplicate review rows")
    models = {}
    for model in ("base", "candidate"):
        old = audit["models"][model]
        recovered = wrong = abstained = 0
        for row in cases:
            if row[model]["category"] != "unresolved":
                continue
            value = extract_final(row[model]["raw"], row["domain"])
            target = Fraction(row["expected"].split()[0])
            if value is None:
                abstained += 1
            elif value == target:
                recovered += 1
            else:
                wrong += 1
        if recovered + wrong + abstained != old["unresolved"]:
            raise ValueError("Unresolved case coverage mismatch")
        models[model] = {"strict_correct": old["strict_correct"], "tolerant_correct": old["tolerant_correct"],
                         "additional_exact": recovered, "additional_wrong": wrong,
                         "still_unresolved": abstained, "final_value_correct": old["tolerant_correct"] + recovered}
    return {"protocol": PROTOCOL, "cases": 120, "models": models, "retrospective": True,
            "reasoning_verified": False, "external_gate_passed": False, "automatic_promotion": False}


def main():
    import argparse
    import json
    from pathlib import Path
    from .logos_omega_internal_diagnostic import load_verified_result, audit_predictions
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--report-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    before, after = load_verified_result(args.result, args.report_sha256)
    report = review_audit(audit_predictions(before, after))
    report["source_report_sha256"] = args.report_sha256
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
