"""Versioned question-only paraphrase extension for six scoped skills.

The v1 reader and its baseline remain frozen. No model, external answer key,
arbitrary execution, or unrestricted number extraction is used.
"""
import re
import unicodedata
from .logos_question_tool import C, N, SUFFIX, answer_question as answer_v1
from .logos_omega_reasoning import rational, solve, verify

PROTOCOL = "logos-question-tool-v2"
# For a natural-language list, the last separator is a conjunction.
def number_list(conjunction):
    return rf"({N}(?:\s*,\s*{N}){{0,14}}\s*,?\s+{conjunction}\s+{N})"

RULES = (
    ("fr", "linear_equation", rf"(?:Détermine|Trouve|Calcule) x sachant que {C}\s*x\s*([+-])\s*{C}\s*(?:vaut|=)\s*{C}"),
    ("en", "linear_equation", rf"What (?:value of x|number x) satisfies {C}\s*x\s*([+-])\s*{C}\s*=\s*{C}"),
    ("fr", "mean", rf"(?:Quelle est|Calcule|Détermine) la moyenne(?: arithmétique)? des nombres {number_list('et')}"),
    ("en", "mean", rf"(?:Compute|Calculate|Find) the (?:arithmetic )?(?:average|mean) of {number_list('and')}"),
    ("fr", "fraction_addition", rf"(?:Combien valent ensemble|Additionne|Calcule la somme de) {C}\s+et\s+{C}"),
    ("en", "fraction_addition", rf"(?:What is|Calculate|Compute) {C}\s+plus\s+{C}"),
    ("fr", "kinetic_energy", rf"Un objet de {C} kg (?:roule|avance|se déplace) à {C} m/s\.\s*(?:Quelle est|Calcule) son énergie cinétique"),
    ("en", "kinetic_energy", rf"An? {C} kg object (?:travels|moves|rolls) at {C} m/s\.\s*(?:What is|Calculate) its kinetic energy"),
    ("fr", "rectangle_area", rf"(?:Quelle est|Calcule) (?:la surface|l'aire) d'un rectangle de longueur {C} m et de largeur {C} m"),
    ("en", "rectangle_area", rf"(?:Calculate|Find) the area of a rectangle {C} (?:metres|meters|m) long and {C} (?:metres|meters|m) wide"),
    ("fr", "ohm_law", rf"Quelle tension (?:apparaît|existe) aux bornes d'une résistance de {C} Ω traversée par {C} A"),
    ("en", "ohm_law", rf"What voltage is across an? {C} Ω resistor carrying {C} A"),
)


def _parse_extra(question):
    if type(question) is not str or not 1 <= len(question) <= 2048 or any(ord(c) < 32 for c in question):
        raise ValueError("Invalid question")
    q = unicodedata.normalize("NFC", question).replace("−", "-").replace("’", "'").strip()
    matches = []
    for language, domain, pattern in RULES:
        body = q.removesuffix(SUFFIX[language])
        m = re.fullmatch(pattern + r"\s*[.?]", body, flags=re.IGNORECASE)
        if m is None:
            continue
        values = list(m.groups())
        if domain == "linear_equation":
            a, sign, b, c = values
            values = [a, str(rational(b) * (-1 if sign == "-" else 1)), c]
        elif domain == "mean":
            values = re.split(r"\s*,\s*|\s+(?:et|and)\s+", re.sub(r",\s+(et|and)\s+", r" \1 ", values[0], flags=re.I), flags=re.I)
        values = [str(rational(v.strip())) for v in values]
        matches.append({"language": language, "domain": domain, "operands": values})
    if len(matches) != 1:
        raise ValueError("Unsupported or ambiguous question")
    return matches[0]


def answer_question(question):
    """Preserve all v1 results; extend only full, explicitly supported questions."""
    prior = answer_v1(question)
    if prior["status"] == "answered":
        return {**prior, "protocol": PROTOCOL, "route": "v1"}
    try:
        parsed = _parse_extra(question)
        proof = solve(parsed["domain"], parsed["operands"])
        if not verify(parsed["domain"], parsed["operands"], proof):
            raise ValueError("Proof verification failed")
    except (ValueError, ZeroDivisionError):
        return {**prior, "protocol": PROTOCOL, "route": "abstained"}
    return {"protocol": PROTOCOL, "mode": "tool_assisted", "status": "answered",
            **parsed, "answer": proof["answer"], "proof": proof, "route": "paraphrase",
            "external_gate_passed": False, "automatic_promotion": False}


def evaluate_regression():
    from .logos_question_coverage import SUPPORTED, PARAPHRASES, REFUSALS
    groups = {}
    for name, rows in (("supported", SUPPORTED), ("known_paraphrases", PARAPHRASES)):
        correct = wrong = abstained = 0
        for language, domain, prompt, target in rows:
            result = answer_question(prompt)
            if result["status"] == "abstained":
                abstained += 1
            elif (result["language"], result["domain"], result["answer"]) == (language, domain, target):
                correct += 1
            else:
                wrong += 1
        groups[name] = {"total": len(rows), "correct": correct, "wrong": wrong, "abstained": abstained}
    groups["refusals"] = {"total": len(REFUSALS), "abstained": sum(answer_question(q)["status"] == "abstained" for q in REFUSALS)}
    return {"protocol": PROTOCOL, "groups": groups, "development_only": True,
            "neural_model_used": False, "external_gate_passed": False, "automatic_promotion": False}


if __name__ == "__main__":
    import json
    print(json.dumps(evaluate_regression(), indent=2))
