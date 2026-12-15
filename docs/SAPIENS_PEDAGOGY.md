# SAPIENS V0.24 — Guided pedagogy

Authenticated POST /v1/sapiens/pedagogy/guided accepts a lesson_id
(python-variables, math-equations, physics-speed) and an events array
(max 12). Each event is {"action":"attempt","answer":"4"},
{"action":"hint"} or {"action":"reveal"}. Send an empty array to start.
The server reconstructs the current practice or transfer phase using the
canonical numeric grader. Hints and explicit solution requests are distinguished
from unaided success; an incorrect answer is not proof of inability.
After the first task is solved or revealed, a different transfer task appears.
The response encourages explanation in the learner's own words and a new
example, but does not grade free-text explanations.

Client-declared history is not trusted proof of actual learning. The endpoint
does not persist personal data, use a language model, update model weights,
certify mastery or independently validate educational outcomes. Static transfer
questions are reproducible examples, not a secure or independent assessment.
No app UI changes or deployment. The next step is independent evaluation.
