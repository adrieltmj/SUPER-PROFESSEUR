# ADRIEL · Parcours des 216 objectifs

Depuis la racine du dépôt, utiliser Python 3.10 ou plus récent.

```sh
python tools/athena_adriel.py --test
python tools/athena_adriel.py --quiz geography:5
python tools/athena_adriel.py --experiment
python tools/athena_adriel.py --questions > exercices.json
python tools/athena_adriel.py --plan reponses.json
python tools/athena_adriel.py --discover history:4 > candidats.json
```

Les réponses sont un objet JSON associant chaque identifiant à une chaîne. Pour commencer, utiliser `{}`. Pour un choix, recopier le libellé. Pour un nombre, répondre dans l’unité demandée sans ajouter son symbole. Les fractions exactes sont acceptées. Le plan revient au premier niveau incomplet de chaque discipline. Conserver les réponses localement. Les réponses en mode quiz interactif ne sont pas enregistrées.

Les 246 exercices incluent 90 nouveaux cas à deux choix. Couvrir 36 disciplines sur six niveaux mesure la présence d’exemples. Un seul choix correct ne suffit pas à démontrer une compétence.

## Épreuve scientifique séparée

```sh
python tools/athena_adriel.py --holdout > epreuve.json
python tools/athena_adriel.py --evaluate predictions.json
```

Transmettre uniquement les questions exportées au modèle. Conserver les prédictions originales, la version des poids et les paramètres d’inférence. Même format de réponses que pour les exercices. Les 72 questions concernent six disciplines au niveau 3. Le corrigé reste accessible dans le dépôt. Vérifier la séparation des données avant toute qualification indépendante. Aucun entraînement ni appel au modèle ne découle de ces commandes.

## Validations restantes

- **08** La recherche ponctuelle envoie le thème du référentiel à Crossref et OpenAlex. Archiver les références, confronter les affirmations aux textes, signaler les contradictions, dater les révisions et contrôler les droits avant intégration. Deux index peuvent décrire le même article. Tester la mise à jour automatique sur une copie avec retour arrière.
- **09** Ajouter des problèmes ouverts et des grilles de correction, mesurer la rétention sur des variantes inédites, relier les démonstrations, le laboratoire, les simulations industrielles et les vues 3D à l’interface. Conserver hypothèses, données, incertitudes et expériences reproductibles.
- **10** Auditer les sauvegardes et les entraînements ADRIEL 14B. Construire des épreuves inédites par discipline et niveau. Mesurer raisonnement, programmation, créativité scientifique et erreurs factuelles avec une revue indépendante. Documenter les lacunes puis réévaluer sur de nouveaux sujets après toute correction. Un score global ne remplace pas le détail par compétence.
- **Produit** Vérifier l’inférence locale et distante, la confidentialité des données, la consommation de mémoire et d’énergie, le mode hors ligne et la restauration après mise à jour. Tester les parcours depuis l’interface. Réserver la compilation des livrables à la phase finale, puis vérifier installation et fonctionnement sur Android, Windows, Linux et macOS physiques.
