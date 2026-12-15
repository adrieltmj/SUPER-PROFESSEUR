"""Stateless guided learning for curated lessons, not a mastery certificate."""
from .pedagogy import LESSONS, Lesson, evaluate

TRANSFER = {
    "python-variables": Lesson("Transfert Python", "", "Après x = 7 puis x = x - 3, quelle est la valeur de x ?", "4",
                               ("Relis la valeur initiale.", "Soustrais 3."), "7 - 3 = 4."),
    "math-equations": Lesson("Transfert équations", "", "Résous 3x - 5 = 16. Donne uniquement x.", "7",
                              ("Ajoute 5 aux deux membres.", "Divise les deux membres par 3."), "3x = 21, donc x = 7."),
    "physics-speed": Lesson("Transfert vitesse", "", "Un objet parcourt 84 mètres en 7 secondes. Donne sa vitesse moyenne en m/s, uniquement le nombre.", "12",
                             ("Utilise distance / durée.", "Divise 84 par 7."), "84 / 7 = 12 m/s."),
}
MAX_EVENTS = 12

def guided(lesson_id, events):
    """Reconstruct the exercise state from client-declared events.

    No persistence, model calls, free-form grading, or independent certification.
    """
    if not isinstance(lesson_id, str) or lesson_id not in LESSONS:
        raise ValueError("Unknown lesson")
    if not isinstance(events, list) or len(events) > MAX_EVENTS:
        raise ValueError("Invalid event history")
    initial = LESSONS[lesson_id]
    current = initial
    phase = "practice"
    attempts = hints = 0
    assisted = False
    feedback = "Essaie de résoudre le problème par toi-même."
    practice_result = None
    transfer_result = None
    solution = None
    for event in events:
        if phase == "complete":
            raise ValueError("Exercise already complete")
        if not isinstance(event, dict) or set(event) - {"action", "answer"}:
            raise ValueError("Invalid event")
        action = event.get("action")
        if action == "attempt":
            answer = event.get("answer")
            if not isinstance(answer, str) or not answer.strip() or len(answer) > 64:
                raise ValueError("Invalid answer")
            attempts += 1
            if evaluate(current, answer):
                result = "correct_first_attempt_unassisted" if not assisted and attempts == 1 else "correct_after_practice"
                feedback = "Réponse correcte. Explique maintenant ta méthode avec tes propres mots."
            else:
                feedback = "Réponse incorrecte. Vérifie ton raisonnement ou demande un indice."
                continue
        elif action in ("hint", "reveal"):
            if "answer" in event:
                raise ValueError("Unexpected answer")
            assisted = True
            if action == "hint":
                if hints >= len(current.hints):
                    raise ValueError("All hints already shown; try or reveal")
                feedback = current.hints[hints]
                hints += 1
                continue
            result = "solution_revealed"
            solution = current.solution
            feedback = "Étudie la méthode, puis essaie de la reproduire sans aide."
        else:
            raise ValueError("Unknown action")
        if phase == "practice":
            practice_result = result
            phase = "transfer"
            current = TRANSFER[lesson_id]
            attempts = hints = 0
            assisted = False
        else:
            transfer_result = result
            phase = "complete"
    return {"lesson_id": lesson_id, "title": initial.title, "concept": initial.explanation,
            "phase": phase, "question": None if phase == "complete" else current.question,
            "feedback": feedback, "revealed_solution": solution,
            "attempts_current": attempts, "hints_used_current": hints,
            "practice_result": practice_result, "transfer_result": transfer_result,
            "independent_transfer_observed": transfer_result == "correct_first_attempt_unassisted",
            "history_source": "client_declared", "mastery_certified": False,
            "neural_alignment_validated": False, "events_remaining": MAX_EVENTS-len(events),
            "reflection": "Explique pourquoi la méthode fonctionne et invente un autre exemple.",
            "limitations": "Exercices fixes, réponses numériques; historique non authentifié, réflexion non évaluée."}
