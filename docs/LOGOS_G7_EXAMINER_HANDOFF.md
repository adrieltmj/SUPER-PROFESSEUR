# G7 — Dossier de remise à un évaluateur indépendant

## Mission

Évaluer LOGOS V3 dans le périmètre des six compétences, sans consulter les réponses du modèle avant de figer l'examen. Cette procédure ne constitue pas une certification.

## Constitution du dossier privé

Préparer 1 200 à 6 000 problèmes distincts, au moins 100 par combinaison de compétence et langue (fr/en). Les identifiants de compétences sont linear_equation, mean, fraction_addition, kinetic_energy, rectangle_area et ohm_law. Chaque ligne du fichier JSON privé contient domain, language, prompt, parameters et id. L'identifiant est le SHA-256 du JSON canonique (clés triées, UTF-8, sans espaces superflus) des quatre autres champs, calculable avec logos_omega_foundation.digest. Pour les équations, les paramètres suivent ax+b=c. Consulter les contrats de solve et recompute pour les autres compétences. Le corrigé indépendant est un objet JSON associant chaque id à une réponse exacte avec unité si nécessaire. Vérifier le sens des énoncés, les unités, la diversité et la provenance. Ne pas réutiliser les exercices d'entraînement ni les cas protégés. Aucun corrigé ni énoncé privé ne doit être commis dans le dépôt public.

## Scellement hors ligne

Depuis une copie du code révisé, avec les deux fichiers dans un emplacement privé :

```sh
python -m super_professeur.logos_omega_examiner seal \
  --questions /chemin/prive/questions.json \
  --questions-sha256 <SHA256_QUESTIONS> \
  --key /chemin/prive/key.json \
  --key-sha256 <SHA256_CORRIGE> \
  --output-dir /chemin/prive/g7-sealed
```

Calculer les empreintes des fichiers avec sha256sum avant le scellement. Le dossier de sortie doit être nouveau. Conserver seal.json sous le contrôle de l'évaluateur, avec les originaux et la date de validation indépendante. Seuls inference.json et son SHA-256 sont remis à l'opérateur GPU. Le logiciel contrôle la cohérence arithmétique et les doublons connus, mais ne peut pas prouver à lui seul l'indépendance, la provenance ou l'adéquation entre énoncé et paramètres.

## Correction et décision

Après inférence autorisée, vérifier les engagements du rapport GPU (question_file_sha256, base_predictions_sha256 et candidate_predictions_sha256) contre le fichier scellé et les prédictions reçues. Utiliser la commande existante de correction hors ligne avec les quatre fichiers et leurs SHA-256. Conserver les résultats neural_only, tool_assisted et symbolic_reference séparés, sans mélanger leurs scores. Exiger au minimum 90 % par cellule, borne inférieure Wilson 95 % d'au moins 80 %, rétention d'au moins 95 % et aucune régression agrégée par cellule. Aucune retouche de l'examen ou du modèle après observation des scores. L'évaluateur indépendant décide de la validité de la procédure; aucun succès automatique ne vaut qualification G8.


## Correction liée au scellement (mode neuronal)

Conserver avant inférence l'empreinte SHA-256 de seal.json auprès de l'évaluateur. Après inférence, calculer et conserver l'empreinte du rapport GPU. Utiliser la commande suivante pour vérifier automatiquement les liaisons entre le scellement, les questions projetées, le modèle V3 épinglé, le rapport et les prédictions :

```sh
python -m super_professeur.logos_omega_examiner grade-sealed \
  --questions questions.json --key key.json \
  --base base.json --candidate candidate.json \
  --seal seal.json --seal-sha256 <SHA256_SCELLEMENT> \
  --report report.json --report-sha256 <SHA256_RAPPORT_GPU> \
  --output notation.json
```

Cette commande est réservée au mode neural_only. Elle refuse les empreintes incohérentes, les identités de modèle différentes et les déclarations d'exécution incompatibles. Les résultats restent non certifiés : les empreintes ne prouvent ni l'origine authentique du rapport GPU ni l'indépendance de l'examen. La commande antérieure reste disponible pour les autres modes et les vérifications non scellées.
