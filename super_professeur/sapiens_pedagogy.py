"""CH08: bilingual, grounded pedagogical pilot; not a neural alignment claim.

Uses only the pinned training curriculum. Hints never include the reference
answer as a separate field. Progress signals do not certify mastery.
"""
import argparse
import json
import re
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from .sapiens_curriculum import generate, validate, oracle, digest

METHODS = {
    "sum": ("Additionner les deux quantités.", "Add the two quantities."),
    "difference": ("Soustraire la quantité retirée de la quantité initiale.",
                   "Subtract the removed quantity from the initial quantity."),
    "product": ("Multiplier le nombre de groupes par la quantité par groupe.",
                "Multiply the number of groups by the amount per group."),
    "share": ("Diviser la quantité totale par le nombre de parts égales.",
              "Divide the total by the number of equal parts."),
    "inventory": ("Calculer le total des caisses, puis soustraire ce qui est retiré.",
                  "Calculate the total in the boxes, then subtract what is removed."),
    "discount": ("Multiplier le prix initial par le pourcentage divisé par 100, puis soustraire cette réduction du prix initial.",
                 "Calculate the discount by dividing the percentage by 100 and subtracting that fraction of the original price."),
}
TEXT = {
    "fr": {
        "concept": "Identifie ce que chaque nombre représente et ce que la question demande.",
        "check": "Vérifie que les unités correspondent et que le résultat répond à la question.",
        "practice": "Essaie cet exercice sans consulter la solution, puis explique ta méthode.",
        "uncertainty": "Exercice arithmétique issu d'un corpus synthétique vérifié par calcul ; aucune validation humaine indépendante.",
    },
    "en": {
        "concept": "Identify what each number represents and what the question asks.",
        "check": "Check that the units match and that the result answers the question.",
        "practice": "Try this exercise without looking at the solution, then explain your method.",
        "uncertainty": "Arithmetic exercise from a computationally checked synthetic corpus; no independent human validation.",
    },
}


@lru_cache(maxsize=1)
def _train():
    splits = generate()
    manifest = validate(splits)
    return tuple(splits["train"]), manifest["corpus_sha256"]


def _row(case_id):
    if not isinstance(case_id, str) or len(case_id) != 64:
        raise ValueError("Invalid training case ID")
    rows, _ = _train()
    for row in rows:
        if row["id"] == case_id:
            return row
    raise ValueError("Unknown or held-out case")


def _method(row):
    return METHODS[row["family"]][0 if row["language"] == "fr" else 1]


def _calculation(row):
    a, b, *rest = row["values"]
    family = row["family"]
    formulas = {
        "sum": f"{a} + {b}",
        "difference": f"{a} - {b}",
        "product": f"{a} × {b}",
        "share": f"{a} ÷ {b}",
        "inventory": f"{a} × {b} - {rest[0]}" if rest else "",
        "discount": f"{a} - ({a} × {b} ÷ 100)",
    }
    result = str(oracle(family, row["values"]))
    if result != row["expected"]:
        raise ValueError("Reference arithmetic mismatch")
    return formulas[family] + " = " + result


def tutor(case_id, mode):
    """Return a hint, worked solution, or distinct practice question."""
    if mode not in ("hint", "explain", "practice"):
        raise ValueError("Unsupported teaching mode")
    row = _row(case_id)
    text = TEXT[row["language"]]
    response = {
        "mode": mode, "language": row["language"], "case_id": case_id,
        "question": row["question"], "scope": text["uncertainty"],
    }
    if mode == "hint":
        response["guidance"] = [text["concept"], _method(row)]
    elif mode == "explain":
        response.update(method=_method(row), calculation=_calculation(row),
                        answer=row["expected"], verification=text["check"])
    else:
        rows, _ = _train()
        candidates = [r for r in rows if r["family"] == row["family"]
                      and r["language"] == row["language"]
                      and r["id"] != case_id and r["expected"] != row["expected"]]
        if not candidates:
            raise ValueError("No distinct practice case")
        practice = candidates[0]
        response.update(practice_id=practice["id"], practice_question=practice["question"],
                        guidance=[text["practice"]])
    return response


def assess_attempt(case_id, answer):
    """Check only numeric correctness; do not infer understanding."""
    row = _row(case_id)
    if not isinstance(answer, str) or not 1 <= len(answer.strip()) <= 64:
        raise ValueError("Answer must be a bounded numeric string")
    answer = answer.strip().replace(",", ".")
    if not re.fullmatch(r"[+-]?[0-9]{1,30}(?:[./][0-9]{1,30})?", answer):
        raise ValueError("Unsupported numeric format")
    try:
        value = Fraction(answer)
    except (ValueError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError("Invalid numeric answer") from exc
    return {"case_id": case_id, "correct": value == Fraction(row["expected"]),
            "mastery_certified": False, "method_assessed": False}


def export(directory):
    """Export a separate SFT pilot, not compatible with the expression-only scorer."""
    rows, corpus_sha = _train()
    examples = []
    instructions = {
        "fr": {"hint": "Donne un indice sans fournir la réponse finale.",
               "explain": "Explique la méthode, le calcul et la vérification.",
               "practice": "Propose un exercice similaire sans réponse."},
        "en": {"hint": "Give a hint without the final answer.",
               "explain": "Explain the method, calculation and verification.",
               "practice": "Offer a practice exercise without its answer."},
    }
    for row in rows:
        for mode in ("hint", "explain", "practice"):
            target = tutor(row["id"], mode)
            # Internal IDs/metadata are not model targets.
            target = {k: v for k, v in target.items() if k not in
                      ("case_id", "practice_id", "question", "mode", "language")}
            examples.append({
                "source_id": row["id"], "language": row["language"],
                "family": row["family"], "mode": mode,
                "prompt": instructions[row["language"]][mode] + "\n" + row["question"],
                "completion": json.dumps(target, ensure_ascii=False, sort_keys=True),
            })
    manifest = {
        "version": "pedagogical-alignment-v1", "examples": len(examples),
        "source_corpus_sha256": corpus_sha, "examples_sha256": digest(examples),
        "heldout_used_for_training": False, "training_performed": False,
        "independent_semantic_review": False, "automatic_promotion": False,
    }
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "pedagogy_train.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in examples),
        encoding="utf-8")
    (directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export(args.output), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
