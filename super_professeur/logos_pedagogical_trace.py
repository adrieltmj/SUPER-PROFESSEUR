"""Render a verified canonical calculation as a bounded bilingual explanation.

No neural reasoning, learner diagnosis, or independent pedagogical validation.
All numerical steps come exclusively from the reverified proof.
"""
from .logos_omega_reasoning import verify

METHODS = {
    "linear_equation": {
        "fr": ("Isoler x en conservant l'égalité.", ("Soustraire le terme constant b des deux membres.", "Diviser les deux membres par le coefficient non nul de x.")),
        "en": ("Isolate x while preserving equality.", ("Subtract the constant b from both sides.", "Divide both sides by the nonzero coefficient of x.")),
    },
    "mean": {
        "fr": ("La moyenne arithmétique est la somme divisée par le nombre de valeurs.", ("Additionner toutes les valeurs.", "Diviser la somme par le nombre de valeurs.")),
        "en": ("The arithmetic mean is the sum divided by the number of values.", ("Add all the values.", "Divide the sum by the number of values.")),
    },
    "fraction_addition": {
        "fr": ("Additionner les fractions en utilisant un dénominateur commun.", ("Calculer exactement la somme des fractions.",)),
        "en": ("Add fractions using a common denominator.", ("Calculate the exact sum of the fractions.",)),
    },
    "kinetic_energy": {
        "fr": ("En mécanique classique, E = m × v² / 2, avec la masse en kg et la vitesse en m/s.", ("Élever la vitesse au carré.", "Multiplier par la masse.", "Diviser par deux pour obtenir l'énergie en joules.")),
        "en": ("In classical mechanics, E = m × v² / 2, with mass in kg and speed in m/s.", ("Square the speed.", "Multiply by the mass.", "Divide by two to obtain energy in joules.")),
    },
    "rectangle_area": {
        "fr": ("L'aire d'un rectangle est le produit de ses deux dimensions en mètres.", ("Multiplier la longueur par la largeur pour obtenir des mètres carrés.",)),
        "en": ("The area of a rectangle is the product of its two dimensions in metres.", ("Multiply length by width to obtain square metres.",)),
    },
    "ohm_law": {
        "fr": ("Pour un conducteur ohmique, U = R × I, avec R en ohms et I en ampères.", ("Multiplier la résistance par le courant pour obtenir des volts.",)),
        "en": ("For an ohmic conductor, V = R × I, with R in ohms and I in amperes.", ("Multiply resistance by current to obtain volts.",)),
    },
}
SYMBOLS = {"sum": " + ", "sub": " − ", "mul": " × ", "div": " ÷ "}


def pedagogical_trace(domain, operands, proof, language):
    """Return no explanation for an unverified proof; never interpret model text."""
    if language not in ("fr", "en") or domain not in METHODS:
        return None
    if not verify(domain, operands, proof):
        return None
    method, descriptions = METHODS[domain][language]
    if len(descriptions) != len(proof["steps"]):
        return None
    steps = []
    for description, step in zip(descriptions, proof["steps"]):
        expression = SYMBOLS[step["operation"]].join(
            "(" + v + ")" if v.startswith("-") or "/" in v else v
            for v in step["operands"])
        steps.append({"explanation": description, "calculation": expression + " = " + step["result"]})
    return {"language": language, "method": method, "steps": steps,
            "answer": proof["answer"], "scope": "canonical arithmetic only",
            "external_validation": False}
