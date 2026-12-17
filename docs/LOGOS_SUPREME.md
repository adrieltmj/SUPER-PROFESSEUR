# LOGOS SUPREME — socle expérimental consolidé

Le nouveau module logos_supreme fournit des primitives hors ligne, à intégrer dans un exécuteur neuronal isolé. Il ne charge pas de modèle distant, ne lance pas automatiquement d'entraînement et ne promeut aucun checkpoint.

- Récupération : logos_recovery vérifie l'archive historique et les paires LoRA standard ; verify_snapshot vérifie tous les fichiers d'un instantané local contre un manifeste obtenu indépendamment.
- Sélection : select compare exclusivement les réponses brutes de développement, exige une domination stricte sans perte des cas corrects et refuse les ex aequo ou candidats incomparables.
- Diagnostic : diagnose transmet uniquement les questions à une fonction d'inférence fournie par l'opérateur. Les résultats sont conservés tels quels et les scores recalculés.
- Corpus : audit_corpus valide les métadonnées déclarées, les huit domaines et deux langues, la séparation par groupe et source réservée, et les doublons normalisés. prepare_training n'encode que la partition train. Cela ne vérifie pas la provenance ni l'indépendance sémantique.
- Connaissances, raisonnement, science, pédagogie, multimodal, outils, correction, alignement : étiquettes de curriculum et seuils objectifs par langue, pas des capacités apprises. Il manque le corpus réel et sa revue. Les tâches ouvertes et la perception visuelle/audio exigent des méthodes supplémentaires.
- Entraînement : train_adapter effectue un apprentissage supervisé LoRA CPU FP32 sur des couches Linear d'un modèle causal fourni localement, masque la partie question dans la perte, borne les pas et le temps de boucle, contrôle la finitude, gèle le modèle de base et vérifie son état. Limite temporelle coopérative ; un processus isolé avec délai dur externe est obligatoire pour une exécution réelle. Format d'adaptateur de référence interne, distinct des archives PEFT historiques.
- Qualification : grade et qualify recalculent les réponses exactes et numériques sur des jeux réservés, avec seuils par cellule et absence de pertes protégées. Le passage du contrôle objectif ne vaut pas qualification : revue humaine, corpus externe, provenance et journal d'inférence restent nécessaires. Le verrou du holdout de diagnose est une protection d'appel, pas un contrôle d'accès au corpus. Le choix du candidat et les engagements doivent être gelés par l'opérateur avant ouverture.
- Optimisation et intégration : applied_adapter contrôle la base exacte, les dimensions et valeurs des matrices, applique temporairement l'adaptateur et rétablit les couches originales. Pas de quantification réelle, d'accélération GPU ou d'activation dans l'interface.

## Essais

36 tests locaux réussis (16 récupération + 20 nouveaux). PyTorch CPU 2.10.0 et safetensors 0.7.0. 80 mises à jour sur un petit réseau synthétique embedding+Linear, deux associations apprises, sauvegarde/relecture safetensors et conservation des poids de base. Correction d'un faux rejet d'empreinte dû aux noms temporaires des couches LoRA. Les scores de sélection et de qualification sont testés sur des réponses de fixtures, pas sur un modèle réel.

Reproduction : python -m pytest -q -s tests/test_logos_recovery.py tests/test_logos_supreme.py

## État de livraison

L'archive historique LOGOS V3 et les poids de base réels restent indisponibles ici. Aucun modèle 7–8B n'a été chargé, entraîné, sélectionné ou qualifié. Le socle ne constitue pas une chaîne de production complète : il faut encore un chargeur et tokenizer identifiés, un exécuteur de génération, un corpus réel audité, des évaluations indépendantes ouvertes et multimodales, des essais de quantification et une intégration protégée dans SUPER PROFESSEUR. Aucun RunPod, CI dispatch ou compilation.
