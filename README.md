# SUPER PROFESSEUR — Foundation v0.1.0

Advanced Universal Scientific and Educational Artificial Intelligence — Autonomous Research, Continuous Learning, Knowledge Discovery, Scientific Validation and Human Intellectual Evolution.

Apprendre. Découvrir. Transmettre. Évoluer.

Prototype local de pédagogie progressive : cours, question, indices, correction. Trois leçons d'exemple en français (Python, maths, physique). Aucun LLM ni apprentissage automatique n'est encore intégré. Aucune dépense API nécessaire.

## Démarrage

Python 3.11+ :

```sh
python -m venv .venv
# Linux/Termux : source .venv/bin/activate
# Windows PowerShell : .venv\Scripts\Activate.ps1
python -m pip install '.[test]'
python -m pytest -q
python -m uvicorn super_professeur.main:app --host 127.0.0.1 --port 8000
```

Ouvrir http://127.0.0.1:8000/docs pour tester les routes interactives. Commencer par GET /lessons, puis GET /lessons/python-variables et POST /lessons/python-variables/attempts avec `{"response":"5"}`.

Ne pas déployer sur Internet en l'état. Voir docs/ARCHITECTURE.md et docs/CHARTER.md. Aucune licence publique de réutilisation n'est accordée par ce prototype.
