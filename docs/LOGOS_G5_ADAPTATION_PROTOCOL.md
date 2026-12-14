# G5 — Deux cycles successifs, exception du propriétaire

Autorisation du 14 décembre 2026 : « J'autorise deux cycles supplémentaires d'adaptation neuronale contrôlée, sans autoriser encore de dépenses GPU. » Exception limitée à deux cycles supplémentaires après les trois recettes historiques. Aucun lancement, allocation, téléchargement ou entraînement autorisé à ce stade. V3 et son archive restent immuables; branche principale inchangée.

## Plan expérimental pré-déclaré
- Point de départ : modèle Qwen2.5-7B-Instruct figé, adapter V3 et manifest aux empreintes déjà épinglées. Le cycle 2 doit charger le checkpoint accepté du cycle 1, pas repartir de la base.
- Deux curricula déterministes de 108 exemples chacun, trois passages de 36 cellules compétence/langue/niveau. Cycle 1 : 72 exemples exacts issus de V3, 36 distincts hors sélections V2/V3. Cycle 2 : 36 issus de V3, 36 rejoués du cycle 1, 36 distincts hors sélections V2/V3 et cycle 1. La nouveauté est relative à ces sélections connues, non à tout le préentraînement ou à V1. Aucun choix selon les résultats des diagnostics/audits; aucun exemple G7. Corpus figé, réponses exactes recalculées, pas de nouvelles sources. Pas d'entraînement sur données non autorisées.
- Configuration proposée identique aux limites V3 : LoRA rang 8, alpha 16, q_proj/v_proj, LR 2e-5, KL 1.0 envers la base figée, un passage par exemple, microbatch 1, 108 pas maximum par cycle, 512 tokens par séquence et 32768 tokens cumulés maximum par cycle. Préflight tokenizer et validation de tous les exemples obligatoires. La boucle historique initialise un nouvel adapter : elle ne doit PAS être exécutée telle quelle pour G5. Un opérateur de reprise spécifique, vérifié et testé, reste à implémenter.
- Mesurer les prédictions neuronales seules avec le protocole interne 120 questions, greedy 384 tokens, mêmes prompts et lecteur strict; réutilisation du diagnostic connue, non équivalente à G7. Vérifier les fichiers privés originaux, reproduire V3 avant modification, enregistrer les identités et sorties brutes, sauvegarder et recharger chaque candidat. Mesurer rétention du parent et de V3 >=95% sans baisse par cellule; exiger au moins un gain strict net sur le parent avant passage au cycle suivant. Pour le cycle 2 exiger également >=95% de rétention de la base originelle, sans régression par cellule. Ces garde-fous expérimentaux conservateurs ne remplacent aucun critère G5/G7. Arrêter si résultat incomplet, stagnation, échec de rétention, changement de base, échec de restauration ou budget expiré; aucun troisième cycle supplémentaire, aucun ajustement après examen, aucune promotion automatique.
- Le scoreur CPU compare des dictionnaires complets et ne peut authentifier ni leur origine ni l'exécution. L'acceptation G5 reste humaine et exige des preuves réelles de deux cycles, restauration, rollback, rétention et non-régression. G7 demeure strictement indépendant.

## Préparation sans GPU

```bash
python -m super_professeur.logos_g5_adaptation_plan --output g5-plan.json
```

La commande génère exclusivement les curricula et leurs empreintes, sans charger de modèle ni entraîner. Les fixtures évaluent les garde-fous sur des sorties synthétiques, pas les performances du modèle. Les tests et les empreintes réelles du plan sont à vérifier avant toute exécution.

## Conditions restantes avant une dépense

1. Vérifier CI, calculer les empreintes du plan et préflight tokenizer.
2. Obtenir/consigner la revue des permissions et de la pédagogie des données à entraîner (G2). Pas de licence ou d'autorisation inventée.
3. Implémenter et tester la reprise réelle d'adapter et la chaîne d'évidence, déterminer la machine et un plafond de temps/coût réaliste, avec arrêt natif.
4. Demander une autorisation GPU distincte, spécifique au premier cycle et à ses évaluations. Deuxième cycle seulement si le premier satisfait les garde-fous et si le budget spécifique est autorisé.

Aucune formation supplémentaire n'a eu lieu. Aucun GPU autorisé par le présent document. Programmation, apprentissage sur nouvelles sources et recherche scientifique reproductible restent des extensions distinctes, sans affirmation de compétence acquise.


## Primitives de reprise (étape technique)

Le module logos_g5_resume fournit preflight(cycle, tokenizer), inspect_v3_parent(path) et load_v3_parent(base, path, confirm_restore=True). Le préflight vérifie chaque masque de supervision, les limites et les empreintes des encodages. Le chargement reprend V3 en mode LoRA entraînable, vérifie les 112 tenseurs et 2 523 136 paramètres et les empreintes réelles de la base et de l'adapter; il ne modifie aucun poids. Le futur opérateur devra encore contrôler l'autorisation, les données et la chaîne du parent C1, l'arrêt natif, les évaluations et les sauvegardes avant toute optimisation. Aucun point d'entrée d'entraînement n'est exposé ici. Tests en attente; le tokenizer réel, le chargement 7B et la reprise effective restent non exécutés.


## Chaîne d'évidence des deux cycles

Le module logos_g5_cycle_evidence contrôle une ou deux sorties ordonnées. Chaque dossier de cycle doit contenir training.json, adapter-step-108/ (manifest + safetensors) et evaluation/{report.json,base.json,candidate.json} avec les empreintes de rapports conservées séparément. Le futur exécuteur doit produire les champs attendus par review_chain (identité parent, curriculum, préflight, base avant/après, checkpoint restauré, 108 pas, identité du candidat). Le scoreur exige les prédictions de base strictement identiques à l'archive originelle; toute divergence bloque cette voie et doit être expliquée sans réécrire la référence. Le second cycle est refusé si les métriques internes du premier échouent. Les déclarations de provenance et d'entraînement ne sont pas authentifiées par les hashes; aucune autorisation automatique ne résulte du rapport. Aucun entraînement ni preuve réelle de cycle à cette étape. Le mode multi-lots pour les nouveaux adapters nécessite une extension séparée; l'évaluateur historique G7 reste inchangé.
