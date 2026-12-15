# SUPER PROFESSEUR — SAPIENS 0.5

Apprendre. Découvrir. Transmettre. Évoluer.

Mission : développer l'autonomie intellectuelle humaine par l'acquisition, la recherche, la vérification et la transmission du savoir.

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

## OMEGA — atelier local (candidat de développement)
Sur la branche de développement, ouvrir http://127.0.0.1:8000/atelier après démarrage du serveur. Ne pas exposer le serveur sur Internet. Neuf outils pédagogiques et scientifiques à paramètres JSON, authentification locale et résultats textuels. La qualification du paquet Python est distincte des applications natives et de la validation du modèle. Voir docs/OMEGA_BATCH_96_100.md. Publication V1.0 bloquée tant que les contrôles restants ne sont pas satisfaits.

## EXPERT SUPREMACY — candidat de développement
L'atelier local comporte des projets privés, des éditeurs texte et un tableur exact, ainsi que des outils scientifiques supplémentaires. Les 100 chantiers EXPERT SUPREMACY sont abordés, mais la qualification indépendante, le modèle neuronal, les appareils réels et Android restent des conditions de publication. Voir docs/OMEGA_196_200.md. Les candidats exécutables de bureau ne sont pas des installateurs signés. Ne pas exposer sur Internet.
