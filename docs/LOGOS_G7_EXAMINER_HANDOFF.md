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


## Exécution fractionnée (G7)

Les 1 200 problèmes exigent au minimum 2 400 générations appariées. Une session unique de 30 minutes n'est pas garantie suffisante. L'évaluateur fixe avant toute inférence des plages contiguës sur le fichier inference.json scellé (indices à partir de zéro). Le programme GPU existant accepte --offset et --count pour traiter une plage sans modifier les paramètres de génération ni le modèle. Chaque plage terminée produit ses propres base.json, candidate.json et report.json, avec engagements du fichier complet, du modèle et de la plage. Un dossier interrompu sans rapport final ne constitue pas une preuve exploitable; conserver l'incident, ne pas sélectionner les réponses selon leur exactitude.

L'opérateur doit disposer d'une autorisation de budget et d'une limite native de temps avant chaque démarrage; aucune taille de plage ne garantit une durée GPU. Ne pas enchaîner automatiquement des redémarrages. Mesurer les temps sur un lot technique distinct de l'examen si nécessaire, sans retoucher le modèle ni le barème après consultation du véritable examen. L'outil de fusion s'exécute sur CPU avec tous les rapports et leurs empreintes, sans corrigé :

```sh
python -m super_professeur.logos_omega_gpu_exam merge \
  --questions inference.json --questions-sha256 <SHA256_INFERENCE> \
  --shard-report lot1/report.json <SHA256_RAPPORT_1> \
  --shard-report lot2/report.json <SHA256_RAPPORT_2> \
  --output merged
```

Ajouter un argument --shard-report pour chaque lot. La fusion refuse toute lacune, duplication, identité différente ou prédiction altérée. Le rapport agrégé et les deux fichiers de prédictions sont utilisables avec grade-sealed. Les engagements doivent être conservés indépendamment; la fusion ne prouve pas l'authenticité des rapports. Aucun examen réel exécuté ni coût mesuré à ce stade.


## Diagnostic interne préalable (distinct de G7)

Décision propriétaire : diagnostic technique de 120 problèmes, 10 par cellule, sans remplacement du vrai examen. Le générateur déterministe omega_internal_diagnostic (module logos_omega_internal_diagnostic) exclut les identités canoniques du corpus d'entraînement et des partitions Foundation. Les identités produites sont également exclues de validate_questions pour le futur examen. Le diagnostic est reproductible et non secret; aucune prétention d'indépendance ni de décontamination intégrale du préentraînement. Préparation CPU : python -m super_professeur.logos_omega_internal_diagnostic --output diagnostic. Le fichier inference.json seul est utilisé pour la génération. Le GPU accepte explicitement --internal-diagnostic avec le fichier et son SHA-256; il refuse tout autre contenu dans ce mode. Le rapport porte le mode internal_diagnostic, incompatible avec la fusion et la correction scellée G7. Les paramètres de génération sont inchangés. Les 120 problèmes impliquent 240 générations, mais la durée réelle est inconnue. Plafond par session 30 minutes au tarif vérifié de 0,59 USD/h, soit 0,295 USD de calcul nominal hors stockage et autres frais; pas d'autorisation de démarrage implicite. Le contrôleur distant et la récupération de rapports doivent être validés avant toute exécution payante. Pas de nouveau modèle ni de recette d'entraînement.


## Contrôleur du diagnostic

Le module runpod_diagnostic_operator vérifie le dépôt local épinglé et la machine existante, puis exécute une seule plage équilibrée (12 problèmes par défaut) avec bail natif de 30 minutes, limite interne et arrêt vérifié. Sans --confirm-paid-start, aucun démarrage. La récupération locale valide les trois fichiers et les identités du modèle avant l'arrêt; les preuves distantes restent sur /workspace. Aucun redémarrage automatique. Lancer le premier lot uniquement après CI verte et accord de dépense, avec --offset 0 --count 12. Estimation nominale par bail 0,295 USD, marge de deux minutes 0,315 USD, hors stockage et autres frais. Ne pas extrapoler une durée totale avant chronométrage réel. Les autres lots requièrent autorisation; fusionner ensuite avec la commande merge et --internal-diagnostic, et noter avec logos_omega_internal_diagnostic score --result merged --report-sha256 SHA256. Aucun score incomplet ni validation G7 externe. 


### Incident réseau du lot 03 (2026-12-14)

Le terminal opérateur a reçu URLError / ConnectionResetError 104 pendant la lecture de exit_code. Le pod est confirmé EXITED, mais aucun rapport local du lot 03 n'a été récupéré. Le nouveau contrôleur réessaie uniquement les lectures idempotentes sur erreurs transitoires, de façon bornée par le délai local; jamais le démarrage, l'écriture du bundle ou le lancement du worker. Avec --recover-root /workspace/super-professeur-diagnostic-86c3e2f8fbc64d4f9c9e83399bd2b216, une nouvelle session explicitement autorisée vérifie d'abord le rapport final persistant. S'il existe, elle récupère et valide les trois fichiers sans réinférence. S'il manque mais que le dossier existe, elle exécute la plage autorisée dans un nouveau dossier, sans effacer l'ancienne preuve. Un rapport présent mais invalide ne déclenche pas de nouvelle inférence. La disponibilité effective du rapport distant reste inconnue tant que le pod est arrêté. 
