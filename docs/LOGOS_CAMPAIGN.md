# LOGOS SUPREME — Campagne des quatre phases

## Plan d'attaque

- Phase I : récupération LoRA historique, identité du snapshot local, tokenizer et modèle Safetensors en lecture locale, corpus de départ, diagnostic de développement et sélection sans régression.
- Phase II : préparation des exemples de chat avec séparation question/réponse, apprentissage supervisé LoRA CPU FP32 de référence, validation du corpus. Les nouvelles fonctions de chargement Transformers et de génération ne constituent pas une qualification de modèle réel.
- Phase III : registre local de sources textuelles avec empreintes SHA-256, revue déclarée, quarantaine par défaut et recherche littérale avec provenance. Comparaison numérique des prédictions aux observations, sans prétendre prouver une découverte. Aucun accès Internet ni modification automatique des poids.
- Phase IV : contrôle objectif indépendant existant, rapports privés non écrasables, conservation des poids de base et restauration d'adaptateur. Quantification, GPU/NPU, évaluation humaine indépendante et intégration de production restent à réaliser.

## Exécution locale

Depuis le répertoire du paquet, Python 3.11+ :

```sh
python -m super_professeur.logos_campaign
python -m super_professeur.logos_campaign seed --output corpus-initial.json
python -m pytest -q tests/test_logos_recovery.py tests/test_logos_supreme.py tests/test_logos_campaign.py tests/test_logos_evidence.py
```

Le corpus est un générateur reproductible de 240 exercices synthétiques bilingues (192 train, 48 dev, 0 holdout), couvrant cinq catégories : raisonnement arithmétique, physique élémentaire, correction, choix d'outil et incertitude. Les exercices dev partagent des familles avec train : pas de preuve de généralisation. Les catégories connaissances générales, pédagogie ouverte, multimodalité réelle et programmation avancée nécessitent de nouvelles données. Pas de corpus indépendant fourni. Les sources du corpus doivent être complétées et revues avant entraînement réel.

Le diagnostic optionnel utilise PyTorch et Transformers installés dans un environnement local dédié. Avec un snapshot local exact, un manifeste JSON de hachages SHA-256 obtenu indépendamment, un plafond de taille choisi selon le matériel et une autorisation locale, utiliser `python -m super_professeur.logos_campaign diagnostic --help`. L'exécution doit être isolée et soumise à une limite dure de RAM et de temps externe ; la taille sur disque ne borne pas la mémoire FP32. Le chargement désactive le code distant et impose Safetensors, mais exige un environnement et des fichiers locaux de confiance. Aucun téléchargement automatique, aucun entraînement depuis la CLI. Les rapports de diagnostic incluent les sorties brutes et identités ; aucune promotion automatique. Le module Transformers n'était pas disponible dans l'environnement de test, ni les véritables poids ; seul le chemin de garde du chargeur et la génération avec doublures ont été testés. Aucun diagnostic réel de grand modèle.

## Vérification locale

Quatre processus pytest indépendants exécutés en parallèle : récupération 16, socle 20, campagne 15, sources 6, soit 57 tests réussis. Le scénario LoRA synthétique a exécuté 80 mises à jour, préservé les poids de base et rechargé deux associations apprises. Ce n'est pas un score d'intelligence. Les vérifications de sources portent sur des fixtures ; l'authenticité de la revue, l'indépendance des observations et la vérité scientifique ne sont pas prouvées. Aucun sous-agent autonome, aucune compilation APK, aucun entraînement de grand modèle et aucune activation RunPod.

## Blocages réels

Archive LOGOS V3 et modèle de base exact non accessibles ; tokenizer/révision/licence à vérifier. Corpus large, données multimodales, comparaison de vrais modèles, entraînement, recherche connectée contrôlée, découverte indépendante, quantification, performances matérielles et intégration complète à réaliser. Ne pas déclarer une phase qualifiée à partir des seuls tests logiciels.
