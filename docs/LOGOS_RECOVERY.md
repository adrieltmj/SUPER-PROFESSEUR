# LOGOS SUPREME — étape 01 : récupération contrôlée

Cette étape complète `logos_archive` par un inventaire structurel en lecture seule des adaptateurs LoRA causaux standard. Elle contrôle l'archive historique LOGOS V3 selon son engagement SHA-256, sa taille (118 416 619 octets) et ses 59 fichiers. Elle identifie les couples `adapter_config.json` / `adapter_model.safetensors`, signale les configurations non prises en charge, vérifie les paires A/B, les rangs, dimensions, types et cibles déclarées, et produit les dimensions attendues des matrices de base. Elle exige une identité de dépôt et une révision de 40 caractères hexadécimaux pour identifier un candidat de manière précise ; si elles manquent, elles sont signalées comme obstacles. Les révisions et dépôts déclarés ne sont pas authentifiés par ce contrôle.

Sur la tablette, depuis le dépôt mis à jour :

```sh
python -m super_professeur.logos_recovery --archive ~/logos-private-backup/logos-v3.zip --output logos-v3-recovery.json
```

Le rapport est créé uniquement si son chemin n'existe pas, avec des permissions privées sur les systèmes qui les prennent en charge. Conserver l'archive et le rapport dans un dossier privé. Le chemin d'archive est celui indiqué par la documentation historique ; utiliser le chemin réel si différent. Aucun téléchargement, extraction, chargement des poids, exécution de pickle ou activation. Les fichiers binaires non reconnus ne sont pas interprétés. Les configurations LoRA complexes sont hors périmètre et doivent être examinées séparément.

`structural_candidate` ne constitue ni une preuve d'identité du modèle de base, ni une validation des valeurs numériques des poids, ni une qualification d'inférence. Le prochain contrôle doit obtenir la base exacte et son tokenizer, vérifier leurs empreintes et les formes réelles des tenseurs, puis exécuter un diagnostic indépendant avant de décider d'un entraînement. Aucun checkpoint n'est promu automatiquement.

Tests locaux : 16 tests ciblés réussis sur des archives synthétiques, incluant les refus de rang, paire, cible, configuration, chemin et empreinte incorrects. L'archive historique privée n'est pas accessible dans l'environnement de test ; aucun modèle réel ni GPU n'a été utilisé. Aucun entraînement ni compilation. La récupération physique reste bloquée jusqu'à l'accès à l'archive.
