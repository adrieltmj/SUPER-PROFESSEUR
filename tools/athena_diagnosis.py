"""Aggregate observable symptoms, never infer a reasoning process from a short answer.

Called by athena_breakdown after journal verification. Exercises are suggestions
for independent review only. No individual benchmark content is exported.
"""
from collections import Counter
from fractions import Fraction
import re

from .athena_receipt import require

PRACTICE = {
    "math": "Comparer deux méthodes de dénombrement sur des ensembles qui se recoupent.",
    "physics": "Vérifier les unités et les cas limites d’un circuit électrique inédit.",
    "chemistry": "Convertir les unités puis vérifier le signe d’un bilan de matière.",
    "probability": "Construire un tableau des événements possibles avant de conditionner.",
    "computing": "Tracer les états successifs d’une mémoire sur une nouvelle suite d’accès.",
    "statistics": "Comparer les rangs centraux d’échantillons pairs et impairs.",
    "logic": "Chercher un contre-exemple avant de déclarer une proposition nécessaire.",
    "uncertainty": "Comparer un cas déterminé et un cas où une mesure indispensable manque.",
}
ACTIONS = {
    "empty": "Contrôler la génération et les critères d’arrêt avant toute correction.",
    "unparsed": "Examiner la compatibilité du format avec le correcteur avant de conclure.",
    "invalid_fraction": "Repérer les divisions par zéro avant de rendre une fraction.",
    "opposite_sign": "Contrôler le sens de la soustraction et la convention de signe.",
    "number_without_evidence": "Identifier les données manquantes avant de proposer une valeur.",
    "abstention": "Vérifier si les données disponibles suffisent pour conclure.",
    "equivalent": "Comparer les conventions d’écriture sans pénaliser une réponse équivalente.",
}
NUMBER = re.compile(r"[+-]?[0-9]+(?:[.][0-9]+|/[0-9]+)?")
PREFIX = re.compile(r"^(?:answer|réponse|reponse|result|résultat)\s*[:=]\s*", re.I)


def symptom(raw, target, score):
    if score["semantic"]:
        return "exact" if score["strict"] else "equivalent"
    if not raw.strip():
        return "empty"
    value = PREFIX.sub("", raw.strip(), count=1).replace("−", "-")
    if value.endswith(".") and not value.endswith(".."):
        value = value[:-1].strip()
    if value.casefold() in ("unknown", "indéterminé", "indetermine"):
        return "abstention"
    if value.casefold() in ("yes", "no", "oui", "non"):
        return "wrong_label" if target in ("YES", "NO") else "wrong_type"
    if len(value) > 100 or not NUMBER.fullmatch(value):
        return "unparsed"
    try:
        number = Fraction(value)
    except ZeroDivisionError:
        return "invalid_fraction"
    if target == "UNKNOWN":
        return "number_without_evidence"
    if target in ("YES", "NO"):
        return "wrong_type"
    if number and number == -Fraction(target):
        return "opposite_sign"
    return "numeric_mismatch"


def diagnose(rows, outputs, grade):
    ids = {row["id"] for row in rows}
    require(ids and len(ids) == len(rows), "invalid suite")
    phases = {}
    for name in ("base", "adapted"):
        index = {r["id"]: r["raw"] for r in outputs[name]}
        require(index.keys() == ids and len(outputs[name]) == len(ids), "invalid outputs")
        phases[name] = index
    counts = Counter()
    for row in rows:
        domain, lang = row["domain"], row["language"]
        require(domain in PRACTICE and lang in {"fr", "en"}, "unknown category")
        uid, target = row["id"], row["expected"]
        before = grade(phases["base"][uid], target)
        raw = phases["adapted"][uid]
        after = grade(raw, target)
        tag = symptom(raw, target, after)
        if tag == "exact":
            continue
        status = ("format_only" if after["semantic"] else
                  "regression" if before["semantic"] else "persistent_error")
        counts[domain, lang, tag, status] += 1
    priority = {"regression": 0, "persistent_error": 1, "format_only": 2}
    items = []
    for (domain, lang, tag, status), n in sorted(
            counts.items(), key=lambda kv: (priority[kv[0][3]], -kv[1], kv[0])):
        items.append(dict(domain=domain, language=lang, symptom=tag, status=status,
                          count=n, review=ACTIONS.get(tag, PRACTICE[domain])))
    return dict(review_queue=items,
                semantic_errors=sum(x["count"] for x in items if x["status"] != "format_only"),
                format_only=sum(x["count"] for x in items if x["status"] == "format_only"),
                training_authorized=False, qualification_pass=False,
                independent_review_required=True)
