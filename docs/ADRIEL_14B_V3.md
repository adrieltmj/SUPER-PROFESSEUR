# ADRIEL 14B V3 · Préparation hors ligne

Base envisagée `Qwen/Qwen3-14B`. Cette version prépare un nouveau corpus. Elle ne restaure pas les poids V2. Ne pas appliquer les adaptateurs LOGOS V3 de Qwen2.5-7B à cette base.

Depuis la racine du dépôt, exécuter dans un environnement privé

```sh
python -m tools.adriel_v3 --prepare preparation-v3
python -m unittest discover -s tests -p 'test_adriel_v3.py'
HF_HUB_OFFLINE=1 python -m tools.adriel_v3 --smoke
```

Les deux premières commandes utilisent la bibliothèque standard. Le test miniature a été exécuté sur CPU avec Python 3.12, torch 2.8.0+cpu, transformers 4.53.3, peft 0.16.0, accelerate 1.9.0 et safetensors 0.5.3. Il effectue une mise à jour sur sept identifiants fictifs puis compare les sorties après restauration sur une base identique.

Le fichier candidate.jsonl contient 246 conversations pour 216 objectifs. Empreinte SHA-256 de la génération testée

```
f8502324cebc1d082010560331424b7d3028dba89108fd36f49e1cdf5bb55249
```

Les 72 énoncés de validation et les 72 énoncés réservés sont comparés après normalisation des nombres, des caractères et des espaces. Les paraphrases peuvent échapper au contrôle. Relire les exemples avant utilisation, vérifier la séparation par famille et prévoir des épreuves indépendantes pour chaque domaine. Une fois utilisés pour apprendre, ces exercices ne mesurent plus la généralisation.

## Sauvegarde pour un futur entraînement

Le pilote d’entraînement devra appeler snapshot avec un modèle PEFT LoRA simple sans modification des embeddings et un répertoire neuf pour chaque étape. Inscrire dans run.json le modèle, sa révision exacte, la configuration, l’étape et l’empreinte du corpus. Conserver séparément l’empreinte renvoyée par snapshot. Les fichiers de l’adaptateur permettent une restauration pour inférence. Ils ne contiennent ni le modèle de base ni l’état de l’optimiseur.

```sh
python -m tools.adriel_v3 --copy "$SOURCE" "$DESTINATION" "$SHA256"
python -m tools.adriel_v3 --verify "$DESTINATION" "$SHA256"
```

Le dossier parent de destination doit exister. Le programme refuse un dossier déjà présent ou le même système de fichiers. Un autre système de fichiers peut être temporaire. Avant de louer un GPU, vérifier la durée de conservation du stockage privé et relire un fichier témoin depuis une autre session. Ne jamais publier de poids ou de jetons dans le dépôt. Sauvegarder régulièrement et maintenir l’arrêt automatique même si la copie échoue.
