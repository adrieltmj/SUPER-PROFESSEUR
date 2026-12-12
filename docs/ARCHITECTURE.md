# Architecture v0.1

Le paquet Python expose une API stateless et un module pédagogique déterministe indépendant. Les futures couches SAPIENS (connaissances), ATHENA (pédagogie), PROMETHEUS (recherche), VERITAS (validation) et EVOLUTION (amélioration contrôlée) devront être découplées par interfaces. Les services futurs incluront PostgreSQL, authentification, stockage de sources et exécution isolée. Aucun de ces services n'est prétendu implémenté ici.

## Limites
Prototype local mono-utilisateur, sans modèle IA, sans base de données ni comptes. Les solutions sont accessibles dans le code source ; les exercices ne sont donc pas des examens sécurisés. Ne pas exposer publiquement l'API sans authentification, quotas et durcissement. Le Dockerfile et le workflow sont fournis mais nécessitent une validation de leurs environnements.

## Prochaine étape
Créer une couche de stockage, établir les identités et leurs autorisations, ajouter un contrat fournisseur de modèles puis des tests pédagogiques comparatifs. Mesurer l'autonomie avec des problèmes nouveaux, sans indices, et des tests différés.
