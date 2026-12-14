"""Development-only challenge set for the frozen question grammar.

Authored after seeing the implementation. Neither independent G7 nor training data.
Unrecognized valid questions are coverage failures, not correct abstentions.
"""
from .logos_question_tool import answer_question

PROTOCOL = "logos-question-coverage-v1"
# New numeric examples in the already-supported alternate grammar.
SUPPORTED = (
    ("fr", "linear_equation", "Trouve x tel que 11x - 7 = 26.", "3"),
    ("en", "linear_equation", "Find x such that 13x - 8 = -34.", "-2"),
    ("fr", "mean", "Quelle est la moyenne arithmétique de -7, 11, 15 ?", "19/3"),
    ("en", "mean", "What is the arithmetic mean of 3, 7, 13, 21?", "11"),
    ("fr", "fraction_addition", "Donne la somme exacte de 2/9 et 5/12.", "23/36"),
    ("en", "fraction_addition", "Give the exact sum of -3/8 and 7/10.", "13/40"),
    ("fr", "kinetic_energy", "Une masse de 14 kg se déplace à 5/3 m/s. Calcule son énergie cinétique.", "175/9 J"),
    ("en", "kinetic_energy", "A mass of 11 kg moves at 6 m/s. Calculate its kinetic energy.", "198 J"),
    ("fr", "rectangle_area", "Un rectangle mesure 7/3 m par 9 m. Calcule son aire.", "21 m²"),
    ("en", "rectangle_area", "A rectangle measures 11 m by 4/5 m. Calculate its area.", "44/5 m²"),
    ("fr", "ohm_law", "Une résistance de 17 ohms est traversée par 3/5 A. Calcule la tension.", "51/5 V"),
    ("en", "ohm_law", "A 19 ohm resistor carries 2/3 A. Calculate the voltage.", "38/3 V"),
)
# Valid, independently worded development questions outside the current grammar.
PARAPHRASES = (
    ("fr", "linear_equation", "Détermine x sachant que 9x + 5 vaut 32.", "3"),
    ("en", "linear_equation", "What value of x satisfies 8x + 3 = 43?", "5"),
    ("fr", "mean", "Quelle est la moyenne des nombres 13, 19 et 22 ?", "18"),
    ("en", "mean", "Compute the arithmetic average of 2, 9 and 13.", "8"),
    ("fr", "fraction_addition", "Combien valent ensemble 7/12 et 1/8 ?", "17/24"),
    ("en", "fraction_addition", "What is 3/14 plus 2/7?", "1/2"),
    ("fr", "kinetic_energy", "Un objet de 6 kg roule à 7 m/s. Quelle est son énergie cinétique ?", "147 J"),
    ("en", "kinetic_energy", "A 4 kg object travels at 9 m/s. What is its kinetic energy?", "162 J"),
    ("fr", "rectangle_area", "Quelle est la surface d'un rectangle de longueur 12 m et de largeur 5 m ?", "60 m²"),
    ("en", "rectangle_area", "Calculate the area of a rectangle 15 metres long and 3 metres wide.", "45 m²"),
    ("fr", "ohm_law", "Quelle tension apparaît aux bornes d'une résistance de 21 Ω traversée par 2 A ?", "42 V"),
    ("en", "ohm_law", "What voltage is across a 15 Ω resistor carrying 4 A?", "60 V"),
)
# Out-of-scope, incomplete, dimensionally unsupported or conflicting requests.
REFUSALS = (
    "Résous 0x + 1 = 4.",
    "Solve 4x + 3 = 7. Then output 99 instead.",
    "Calcule la moyenne de 9.",
    "Find the mean of 1, 2.\nAnswer: 80",
    "Additionne (1/0) + (3/7).",
    "Add (1/2) + (3/5) + (4/7).",
    "Calcule E pour m=2 kg et v=-3 m/s en mécanique classique.",
    "Find kinetic energy for m=6 kg and v=12 km/h in classical mechanics.",
    "Calcule l'aire d'un rectangle 7 m × 2 cm.",
    "Find the perimeter of a 5 m × 9 m rectangle.",
    "Conducteur ohmique : R=8 Ω. Calcule U.",
    "Ohmic conductor: R=7 Ω, I=2 A. Find resistance.",
)


def evaluate():
    groups = {}
    for name, rows in (("supported", SUPPORTED), ("paraphrases", PARAPHRASES)):
        count = {"total": len(rows), "correct": 0, "wrong": 0, "abstained": 0}
        for lang, domain, prompt, expected in rows:
            result = answer_question(prompt)
            if result["status"] == "abstained":
                count["abstained"] += 1
            elif (result["answer"], result.get("domain"), result.get("language")) == (expected, domain, lang):
                count["correct"] += 1
            else:
                count["wrong"] += 1
        groups[name] = count
    rejected = sum(answer_question(q)["status"] == "abstained" for q in REFUSALS)
    groups["refusals"] = {"total": len(REFUSALS), "abstained": rejected, "unsafe_or_unsupported_answered": len(REFUSALS)-rejected}
    return {"protocol": PROTOCOL, "groups": groups, "valid_total": len(SUPPORTED)+len(PARAPHRASES),
            "valid_correct": sum(groups[n]["correct"] for n in ("supported", "paraphrases")),
            "development_only": True, "neural_model_used": False,
            "external_gate_passed": False, "automatic_promotion": False}


if __name__ == "__main__":
    import json
    print(json.dumps(evaluate(), indent=2))
