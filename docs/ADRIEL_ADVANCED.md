# ADRIEL 14B V3 · Problèmes avancés

Depuis la racine du dépôt, avec Python 3.10 ou supérieur et un dossier de destination neuf

```sh
python -m tools.adriel_advanced advanced-v3
python -m unittest discover -s tests -p 'test_adriel*.py'
```

Le fichier candidate.jsonl reprend les 678 conversations antérieures et ajoute 24 problèmes distincts. Comparer son empreinte au fichier reports/adriel_advanced.json. Les fonctions Python exportées sont les fonctions testées, lues directement depuis le module source.

- Programmation. Recherche dichotomique, parcours en largeur, tri topologique, maximum glissant, sac à dos et variance en ligne.
- Raisonnement. Chemin critique, cohérence logique, affectation, partage de charge, impossibilité arithmétique et choix de trajet.
- Démonstrations. Récurrence, irrationalité, principe des tiroirs, contre-exemple, minimisation et norme d’une forme linéaire.
- Recherche. Ablation, étalonnage, biais d’observation, effet d’ordre, efficacité énergétique et validation par groupes.

Les tests de programmation comparent plusieurs fonctions à des références indépendantes. Les contrôles des études de cas portent sur des valeurs et éléments attendus. Les vérifications numériques des démonstrations restent partielles. Prévoir une relecture disciplinaire et des problèmes externes inédits avant qualification. Les données exportées sont des exemples destinés à l’apprentissage. La commande ne lance aucun entraînement.
