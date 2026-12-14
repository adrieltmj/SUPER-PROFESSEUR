"""Question-only bounded FR/EN mathematical grammar; not general language understanding.

No answers, model outputs, identifiers or hidden operands are consumed by
the solver. Unsupported or ambiguous questions are refused, never guessed.
"""
import re
import unicodedata
from .logos_omega_reasoning import rational, solve, verify

PROTOCOL = "logos-question-tool-v1"
N = r"[+-]?[0-9]{1,12}(?:/[0-9]{1,12}|\.[0-9]{1,12})?"
C = rf"({N})"
LIST = rf"({N}(?:\s*,\s*{N}){{1,15}})"
SUFFIX = {
    "fr": " Réponds uniquement par la valeur exacte avec son unité si nécessaire.",
    "en": " Reply only with the exact value and its unit if required.",
}
# The grammar is anchored to the entire question. No free-text number harvesting.
GRAMMAR = [
    ("fr", "linear_equation", rf"Résous {C}x\s*([+-])\s*{C}\s*=\s*{C}\."),
    ("en", "linear_equation", rf"Solve {C}x\s*([+-])\s*{C}\s*=\s*{C}\."),
    ("fr", "mean", rf"Calcule la moyenne de {LIST}\."),
    ("en", "mean", rf"Find the mean of {LIST}\."),
    ("fr", "fraction_addition", rf"Additionne \({C}\)\s*\+\s*\({C}\)\."),
    ("en", "fraction_addition", rf"Add \({C}\)\s*\+\s*\({C}\)\."),
    ("fr", "kinetic_energy", rf"Calcule E pour m={C} kg et v={C} m/s en mécanique classique\."),
    ("en", "kinetic_energy", rf"Find kinetic energy for m={C} kg and v={C} m/s in classical mechanics\."),
    ("fr", "rectangle_area", rf"Calcule l'aire d'un rectangle {C} m × {C} m\."),
    ("en", "rectangle_area", rf"Find the area of a {C} m × {C} m rectangle\."),
    ("fr", "ohm_law", rf"Conducteur ohmique : R={C} Ω, I={C} A\. Calcule U\."),
    ("en", "ohm_law", rf"Ohmic conductor: R={C} Ω, I={C} A\. Find voltage\."),
    ("fr", "linear_equation", rf"Trouve x tel que {C}x\s*([+-])\s*{C}\s*=\s*{C}\."),
    ("en", "linear_equation", rf"Find x such that {C}x\s*([+-])\s*{C}\s*=\s*{C}\."),
    ("fr", "mean", rf"Quelle est la moyenne arithmétique de {LIST} \?"),
    ("en", "mean", rf"What is the arithmetic mean of {LIST}\?"),
    ("fr", "fraction_addition", rf"Donne la somme exacte de {C} et {C}\."),
    ("en", "fraction_addition", rf"Give the exact sum of {C} and {C}\."),
    ("fr", "kinetic_energy", rf"Une masse de {C} kg se déplace à {C} m/s\. Calcule son énergie cinétique\."),
    ("en", "kinetic_energy", rf"A mass of {C} kg moves at {C} m/s\. Calculate its kinetic energy\."),
    ("fr", "rectangle_area", rf"Un rectangle mesure {C} m par {C} m\. Calcule son aire\."),
    ("en", "rectangle_area", rf"A rectangle measures {C} m by {C} m\. Calculate its area\."),
    ("fr", "ohm_law", rf"Une résistance de {C} ohms est traversée par {C} A\. Calcule la tension\."),
    ("en", "ohm_law", rf"A {C} ohm resistor carries {C} A\. Calculate the voltage\."),
]


def understand(question):
    if type(question) is not str or not 1 <= len(question) <= 2048 or any(ord(c)<32 for c in question):
        raise ValueError("Invalid question")
    q = unicodedata.normalize("NFC", question).replace("−", "-").replace("’", "'").strip()
    matches = []
    for language, domain, pattern in GRAMMAR:
        candidate = q.removesuffix(SUFFIX[language])
        m = re.fullmatch(pattern, candidate)
        if not m:
            continue
        values = list(m.groups())
        if domain == "linear_equation":
            a, sign, b, c = values
            values = [a, str(rational(b) * (-1 if sign == "-" else 1)), c]
        elif domain == "mean":
            values = values[0].split(",")
        values = [str(rational(v.strip())) for v in values]
        matches.append({"language": language, "domain": domain, "operands": values})
    if len(matches) != 1:
        raise ValueError("Unsupported or ambiguous question")
    return matches[0]


def answer_question(question):
    try:
        p = understand(question)
        proof = solve(p["domain"], p["operands"])
        if not verify(p["domain"], p["operands"], proof):
            raise ValueError("Proof verification failed")
    except (ValueError, ZeroDivisionError):
        return {"protocol": PROTOCOL, "mode": "tool_assisted", "status": "abstained",
                "answer": None, "external_gate_passed": False, "automatic_promotion": False}
    return {"protocol": PROTOCOL, "mode": "tool_assisted", "status": "answered",
            **p, "answer": proof["answer"], "proof": proof,
            "external_gate_passed": False, "automatic_promotion": False}


def diagnostic():
    # Evaluation imports are deliberately outside the question-only path.
    from .logos_omega_internal_diagnostic import diagnostic_rows, transport
    from .logos_omega_data import recompute
    rows = diagnostic_rows()
    questions = transport(rows)
    predictions = {row["id"]: answer_question(row["prompt"]) for row in questions}
    cells = {}
    for row in rows:
        cell = cells.setdefault(row["domain"] + ":" + row["language"], {"total": 0, "answered": 0, "correct": 0})
        result = predictions[row["id"]]
        cell["total"] += 1
        cell["answered"] += int(result["status"] == "answered")
        target = recompute({"topic": row["domain"], "parameters": row["parameters"]})
        cell["correct"] += int(result["answer"] == target)
    return {"protocol": PROTOCOL, "mode": "tool_assisted", "retrospective": True,
            "cases": len(rows), "cells": cells,
            "answered": sum(c["answered"] for c in cells.values()),
            "correct": sum(c["correct"] for c in cells.values()),
            "neural_model_used": False, "external_gate_passed": False, "automatic_promotion": False}


if __name__ == "__main__":
    import json
    print(json.dumps(diagnostic(), indent=2))
