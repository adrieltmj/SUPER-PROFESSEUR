"""Deterministic educational foundation; no language model is connected yet."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Lesson:
    title: str
    explanation: str
    question: str
    answer: str
    hints: tuple[str, ...]
    solution: str

LESSONS = {
    "python-variables": Lesson("Variables Python", "Une variable est un nom associé à une valeur. L'affectation x = 3 associe x à 3.", "Après x = 3 puis x = x + 2, quelle est la valeur de x ?", "5", ("Commence avec la valeur initiale 3.", "Ajoute 2 à cette valeur."), "3 + 2 = 5. La nouvelle affectation remplace la valeur associée à x."),
    "math-equations": Lesson("Équations linéaires", "Pour isoler une inconnue, applique la même opération aux deux membres de l'équation.", "Résous 2x + 6 = 14. Donne seulement la valeur de x.", "4", ("Soustrais 6 aux deux membres.", "Divise ensuite les deux membres par 2."), "2x = 8, donc x = 4."),
    "physics-speed": Lesson("Vitesse moyenne", "La vitesse moyenne est la distance parcourue divisée par la durée.", "Un objet parcourt 60 mètres en 12 secondes. Quelle est sa vitesse moyenne en m/s ? Donne uniquement le nombre.", "5", ("Utilise distance / durée.", "Calcule 60 / 12."), "60 / 12 = 5 m/s."),
}

def evaluate(lesson: Lesson, response: str) -> bool:
    # Accept exact numeric equivalents such as 5.0, not arbitrary text.
    from decimal import Decimal, InvalidOperation
    try:
        value = Decimal(response.strip().replace(",", "."))
        return value.is_finite() and value == Decimal(lesson.answer)
    except InvalidOperation:
        return False
