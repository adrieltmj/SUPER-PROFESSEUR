# ADRIEL 14B V3 · Exercices de calcul et de vérification

Depuis la racine du dépôt, utiliser un nouveau dossier de sortie.

```sh
python -m tools.adriel_enriched enriched-v3
python -m unittest discover -s tests -p 'test_adriel*.py'
```

Comparer le SHA-256 de candidate.jsonl à reports/adriel_v3_enriched.json. Le générateur reconstruit les 246 conversations initiales et ajoute 36 familles de problèmes, une par discipline. Chaque famille contient trois calculs, six vérifications de réponses et trois demandes d’indice. Les 432 ajouts sont des variantes numériques. Ils renforcent le raisonnement quantitatif et les retours pédagogiques sur 36 objectifs. Les autres objectifs conservent leur couverture initiale.

Les tests recalculent les expressions avec des fractions exactes et contrôlent les verdicts. Le filtre compare les énoncés normalisés avec les 72 questions de validation et les 72 questions réservées du corpus scientifique. Il ne détecte pas toutes les paraphrases. Réserver des familles inédites pour les futures évaluations et regrouper les variantes par family afin de ne pas répartir un même exercice entre entraînement et évaluation.

Ce lot candidat ne modifie aucun poids. Avant entraînement, relire les énoncés et équilibrer la proportion de calculs simples avec des problèmes ouverts et des explications propres à chaque discipline.
