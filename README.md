# SUPER PROFESSEUR — SAPIENS 0.5

Apprendre. Découvrir. Transmettre. Évoluer.

Mission : développer l'autonomie intellectuelle humaine par l'acquisition, la recherche, la vérification et la transmission du savoir.

## Identité ADRIEL
ADRIEL (surnom : Adri) est l'identité de l'intelligence artificielle. ADRIEL 14B est le nom public du modèle neuronal cible, anciennement LOGOS 14B. Les identifiants techniques et sauvegardes historiques restent inchangés. Voir [la politique de compatibilité](docs/ADRIEL_IDENTITY.md). Le renommage ne prouve ni chargement du modèle ni qualification neuronale.

## Démarrage local
Python 3.11+ :
```sh
python -m venv .venv
# Activer l'environnement virtuel selon votre système
python -m pip install '.[test]'
python -m pytest -q
python -m uvicorn super_professeur.main:app --host 127.0.0.1 --port 8000
```
Ou `docker compose up --build`. Ouvrir http://127.0.0.1:8000/docs. Le stockage SQLite persiste dans var/ ou dans le volume Docker.

## Parcours
POST /auth/register puis /auth/login, utiliser le jeton Bearer dans Authorize. GET /lessons, POST /me/lessons/{id}/attempts, GET /me/progress, POST /auth/logout. /engines expose les états réels des 15 programmes. /ready vérifie le schéma.

Trois leçons déterministes de démonstration, sans LLM. Aucun entraînement, appel API externe ou découverte n'est activé. Les résultats des exercices ne prouvent pas la maîtrise. Ne pas exposer sur Internet avant audit et durcissement. Voir docs/ARCHITECTURE.md, docs/CHARTER.md, docs/ROADMAP.md et SECURITY.md. Dépôt public sans licence de réutilisation accordée.

## Intelligence Core 0.3
See docs/INTELLIGENCE_CORE.md for the ten source-linked concepts, versioned corpus, authenticated retrieval tutor, research plans and randomized practice with retention signals. All computation is local, deterministic and without external AI fees. No live web research or neuronal model is enabled.

## Scientific Core 0.4
See docs/SCIENTIFIC_CORE.md for opt-in Crossref metadata acquisition, four fixed mathematical laboratories, experiment reexecution and quarantined hypotheses. No paid API or GPU is required. No original discovery or independently validated physical result is claimed.

## SAPIENS 0.5
Typed reasoning plans, exact systems/statistics, bounded propositional logic and private topic context. See docs/SAPIENS.md for acceptance gates and benchmark. No general intelligence or live model validation is claimed.
