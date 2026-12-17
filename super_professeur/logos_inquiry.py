"""Two-stage numerical study: freeze predictions before revealing observations."""
import math
import platform

from .genesis_symbolic_selection import fit_candidates, predict, _data
from .logos_candidate import digest
from .scientific_tool_registry import execute


def freeze(question, training, validation, coordinates, tolerance, *, sources=None):
    """No holdout outcomes accepted. The caller retains the hash separately."""
    import numpy
    question_plan = execute("prometheus.plan", {"question": question,
                            "publications": [] if sources is None else sources})["result"]
    fit = fit_candidates(training, validation, tolerance=tolerance)
    if not isinstance(coordinates, list) or not 8 <= len(coordinates) <= 500:
        raise ValueError("8..500 unseen coordinates required")
    design = _data([[x, 0] for x in coordinates])
    prior = {float(x) for x, _ in training + validation}
    if any(x in prior for x, _ in design):
        raise ValueError("overlapping forecast coordinates")
    model = fit["selected"]
    protocol = {
        "question": question, "plan": question_plan, "training": training, "validation": validation,
        "coordinates": coordinates, "tolerance": tolerance, "fit": fit,
        "predictions": [predict(model, x) for x, _ in design] if model else [],
        "criterion": "all absolute residuals <= tolerance",
        "versions": {"python": platform.python_version(), "numpy": numpy.__version__},
        "network_authorized": False, "training_authorized": False,
        "independent_review_required": True,
    }
    return {"protocol": protocol, "commitment": digest(protocol)}


def evaluate(frozen, observations, commitment):
    p = frozen["protocol"]
    if digest(p) != commitment or frozen["commitment"] != commitment:
        raise ValueError("changed protocol or commitment")
    if p["fit"]["selected"] is None:
        return {"status": "no_candidate", "commitment": commitment, "novelty_verified": False,
                "independent_review_required": True, "teaching_as_fact_authorized": False}
    held = _data(observations)
    if [x for x, _ in held] != p["coordinates"]:
        raise ValueError("different coordinates or order")
    predicted = p["predictions"]
    measured = [y for _, y in held]
    receipt = execute("veritas.replication", {"predictions": predicted,
        "observations": measured, "absolute_tolerance": p["tolerance"]})
    validation = receipt["result"]
    errors = [v-y for v,y in zip(predicted, measured, strict=True)]
    rejected = [{"x": x, "measurement": y, "prediction": v, "residual": e}
                for (x,y),v,e in zip(held,predicted,errors) if abs(e)>p["tolerance"]]
    baseline = sum(y for _, y in p["training"])/len(p["training"])
    result = {
        "status": "refuted" if rejected else "consistent_on_supplied_points",
        "frozen": frozen, "observations": observations, "counterexamples": rejected,
        "verification": validation, "receipt_sha256": receipt["output_sha256"],
        "bias": math.fsum(errors)/len(errors),
        "rmse": math.sqrt(math.fsum(e*e for e in errors)/len(errors)),
        "constant_baseline_mae": math.fsum(abs(y-baseline) for y in measured)/len(held),
        "novelty_verified": False, "independent_review_required": True,
        "teaching_as_fact_authorized": False, "training_authorized": False,
        "lessons": [
            f"Calcule la différence entre la première prévision ({predicted[0]:.6g}) "
            f"et la première mesure ({measured[0]:.6g}). Compare sa valeur absolue au seuil.",
            "Recalcule la moyenne des erreurs absolues. Compare-la à celle du modèle constant.",
            "Construis un contre-exemple hors échantillon puis compare la stabilité des modèles "
            "sur de nouvelles données sans réutiliser les observations finales pour les régler.",
        ],
    }
    return dict(result, dossier_sha256=digest(result))


def replay(dossier, expected_sha256):
    """Same-environment replay, distinct from an independent experimental replication."""
    p = dossier["frozen"]["protocol"]
    regenerated = freeze(p["question"], p["training"], p["validation"], p["coordinates"],
                         p["tolerance"], sources=[{"doi": d} for d in p["plan"]["sources"]])
    other = evaluate(regenerated, dossier["observations"], regenerated["commitment"])
    if dossier != other or other["dossier_sha256"] != expected_sha256:
        raise ValueError("replay differs from archived dossier")
    return {"replay_matches": True, "independent_replication_verified": False,
            "dossier_sha256": expected_sha256}
