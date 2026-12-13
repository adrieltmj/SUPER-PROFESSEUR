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

## Academy — interface expérimentale
Ouvrir http://127.0.0.1:8000/academy après le démarrage local. Interface responsive en français, reliée au corpus, aux leçons, aux plans de recherche et au suivi des tentatives. Aucun service externe nécessaire. Le jeton de session est conservé uniquement en mémoire de la page. Aucun modèle de conversation générale, voix ou certification indépendante n’est annoncé. Ne pas exposer publiquement avant audit.

Academy II ajoute un laboratoire de quatre modèles, la réexécution des calculs enregistrés, un cahier d’hypothèses privé et le raisonnement contrôlé SAPIENS avec traces. Les résultats restent des calculs de modèles, pas des découvertes validées.

Academy III : courbes SVG interactives des quatre protocoles, lecture des valeurs en tableau accessible et prévisualisation locale approximative séparée des résultats exacts enregistrés par le serveur. Aucun service graphique externe.

Academy IV : atlas du corpus éditorial existant, filtrage par discipline, liens pédagogiques explicites, provenance et accès direct au professeur. Aucun nouveau contenu ni validation scientifique indépendante ; cette interface ne valide pas ALEXANDRIA.

Academy V : entretien pédagogique à trois modes (corpus, calcul contrôlé, brouillon local non vérifié). Historique éphémère limité à 20 échanges ; contexte mathématique explicite et privé, suppression sur nouvel entretien ou déconnexion lorsque le serveur répond. Aucun dialogue général autonome ni mémoire permanente de conversation revendiqués.

Academy VI : synthèse vocale facultative via les voix déclarées locales par le navigateur, lecture manuelle des réponses, vitesse, pause, reprise et arrêt. Aucun microphone, aucune reconnaissance vocale ni conversation audio en direct. Disponibilité et qualité dépendent du système ; les tests simulés ne prouvent pas la lecture sonore sur un appareil réel.

Academy VII : navigation mobile repliable, liens internes par fragment, retour navigateur, gestion du clavier, délai réseau borné à 25 secondes et nettoyage des données affichées lors de la déconnexion. Le test de navigateur CI utilise Chromium/Chrome avec Playwright Core épinglé et produit des aperçus desktop/tablette/mobile. Aucun accès public ou certification de production ne découle de ces tests. Un délai réseau ne garantit pas l’annulation serveur.

### Qualification Academy
Consulter [le dossier de qualification](docs/ACADEMY_RELEASE_CANDIDATE.md) pour les résultats de référence, les instructions de démarrage et les limites. Les nouveaux changements restent soumis aux validations CI.

### Bibliothèque fondamentale V1 (candidate)
42 notions au total, huit disciplines, 43 liens éditoriaux. Les 32 nouvelles fiches sont des résumés originaux préparés avec assistance IA ; les références pointent vers des manuels ou sections identifiables, sans prétendre à une relecture scientifique indépendante. L’enrichissement ne constitue ni entraînement neuronal, ni validation d’ALEXANDRIA. Voir docs/KNOWLEDGE_FOUNDATIONS.md.

### Advanced Knowledge I (candidate)
66 notions dans huit disciplines ; 67 suggestions de relations éditoriales. 24 nouvelles fiches, avec exemples, conditions et limites. Les références sont des points de départ documentaires et non une validation indépendante. Les seuils neuronaux SAPIENS restent inchangés.

### Advanced Knowledge II (candidate)
110 notions en onze disciplines, dont sciences de la Terre, intelligence artificielle et logique ; 111 liens éditoriaux. L’atlas est paginé (40 fiches par page dans l’interface) et les filtres par discipline restent accessibles. Les sources sont des références documentaires, pas une certification indépendante ni un entraînement neuronal.

### Advanced Knowledge III (candidate)
146 notions, seize disciplines et 147 liens éditoriaux. 36 nouvelles fiches en neurosciences, économie, ingénierie, algorithmique, mathématiques et sciences environnementales. Les tests couvrent la pagination au-delà de 120 entrées. Aucun entraînement neuronal ni validation indépendante.

### Advanced Knowledge IV (candidate)
176 notions, 22 disciplines et 177 liens éditoriaux. 30 nouvelles fiches de physique moderne, électronique, robotique, psychologie cognitive et histoire des sciences. Les résumés ont des références documentaires mais pas de revue indépendante ; aucun entraînement neuronal.

### Advanced Knowledge V (candidate)
206 notions, 27 disciplines et 207 liens éditoriaux. 30 nouvelles fiches de cosmologie, génie électrique, IA, physiologie humaine, linguistique et philosophie. Les fiches de santé se limitent à la physiologie générale, sans diagnostic ni prescription. Pas de revue indépendante ni de modification des poids neuronaux.

### Advanced Knowledge VI (candidate)
250 notions, 27 disciplines et 251 relations éditoriales ; 44 fiches supplémentaires. La pagination est testée sur sept pages. Les références documentaires ne constituent pas une revue indépendante ; aucun changement des poids neuronaux.
