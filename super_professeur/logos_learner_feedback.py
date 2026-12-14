"""Bounded learner feedback based on observable answer patterns.

A matching value suggests a possible strategy, never a diagnosis of the
learner's reasoning. No personal profile, answer disclosure or neural update.
"""
from fractions import Fraction as F
from .logos_omega_foundation import parse, DOMAINS
from .logos_omega_data import recompute

HINTS = {
    "format": ("Écris une valeur exacte avec l'unité demandée, si nécessaire.",
               "Write an exact value with the required unit, if needed."),
    "unknown": ("Reprends la règle de calcul et vérifie chaque opération.",
                "Review the calculation rule and check each operation."),
    "ambiguous": ("Plusieurs méthodes pourraient donner cette valeur. Vérifie chaque étape.",
                  "Several methods could produce this value. Check each step."),
    "sign": ("Vérifie le signe du terme constant lorsque tu l'isoles.",
             "Check the sign of the constant when isolating the variable."),
    "coefficient": ("Après avoir isolé le terme en x, vérifie si tu as divisé par son coefficient.",
                    "After isolating the x term, check whether you divided by its coefficient."),
    "sum_only": ("Vérifie si tu as divisé la somme par le nombre de valeurs.",
                 "Check whether you divided the sum by the number of values."),
    "fraction_parts": ("Vérifie la mise au même dénominateur avant d'additionner les fractions.",
                       "Check that the fractions have a common denominator before adding."),
    "half": ("Vérifie le facteur un demi dans la formule de l'énergie cinétique.",
             "Check the factor of one half in the kinetic energy formula."),
    "square": ("Vérifie si la vitesse a bien été élevée au carré.",
               "Check whether the speed was squared."),
    "perimeter": ("Vérifie la distinction entre aire et périmètre.",
                  "Check the distinction between area and perimeter."),
    "voltage_division": ("Vérifie quelle opération relie résistance et courant à la tension.",
                         "Check which operation relates resistance and current to voltage."),
}


def _patterns(domain, p):
    if domain == "linear_equation":
        a, b, c = p
        return {"sign": (c+b)/a, "coefficient": c-b}
    if domain == "mean":
        return {"sum_only": sum(p, F(0))}
    if domain == "fraction_addition":
        a, b = p
        return {"fraction_parts": F(a.numerator+b.numerator, a.denominator+b.denominator)}
    if domain == "kinetic_energy":
        m, v = p
        return {"half": m*v*v, "square": m*v/2}
    if domain == "rectangle_area":
        a, b = p
        return {"perimeter": 2*(a+b)}
    if domain == "ohm_law":
        r, i = p
        return {"voltage_division": r/i} if i else {}
    return {}


def feedback(row, answer):
    """Only trusted practice rows are accepted by the caller; reveal no target."""
    domain, lang = row["topic"], row["language"]
    if domain not in DOMAINS or lang not in ("fr", "en"):
        raise ValueError("Unsupported lesson")
    actual = parse(answer, domain)
    target = parse(recompute(row), domain)
    if target is None:
        raise ValueError("Invalid trusted reference")
    if actual == target:
        return {"kind": "correct", "hint": None, "reasoning_inferred": False}
    if actual is None:
        kind = "format"
    else:
        candidates = _patterns(domain, list(map(F, row["parameters"])))
        matches = [k for k, value in candidates.items() if value == actual and value != target]
        kind = matches[0] if len(matches) == 1 else "ambiguous" if matches else "unknown"
    return {"kind": kind, "hint": HINTS[kind][0 if lang=="fr" else 1],
            "reasoning_inferred": False}
