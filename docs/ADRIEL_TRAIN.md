# ADRIEL 14B V3 · Pilote LoRA

Le module tools.adriel_train ne commande aucun service cloud. Ne jamais démarrer une machine sans fixer et vérifier son arrêt chez le fournisseur. Le contrôle local de délai bloque les calculs suivants deux minutes avant l’échéance. Il ne peut interrompre un chargement bloqué ni arrêter la facturation.

## Avant le pilote

- Obtenir un budget et une durée pour la session. Interdire le redémarrage automatique. Vérifier que le volume survit à l’arrêt du pod.
- Utiliser une révision exacte du dépôt Qwen/Qwen3-14B dans le cache privé de Hugging Face, avec les fichiers safetensors complets. Le chargeur est hors ligne. Prévoir une carte compatible BF16 et un volume privé distinct du disque temporaire.
- Générer le corpus avec python -m tools.adriel_professional pro-v3 et contrôler le manifeste. Aucune conversion depuis LOGOS 7B.
- Exécuter les tests de reprise dans un environnement avec torch, transformers et peft. Le test CPU utilise un modèle miniature aléatoire et des jetons fictifs.

```sh
python -m unittest discover -s tests -p 'test_adriel_train.py'
python -m tools.adriel_train --help
```

## Paramètres

Passer --corpus pro-v3/candidate.jsonl, --revision avec le SHA complet de la base, --storage avec la racine du volume privé, --session avec un nom neuf, --stop-at avec l’heure Unix d’arrêt confirmée et --steps avec la borne absolue d’étapes autorisées. Une étape traite une seule conversation. Un pilote de 100 étapes couvre au plus 100 des 722 exemples. La permutation est déterministe. Les jetons de consigne et de question sont masqués dans la perte.

Le programme écrit l’adaptateur, l’optimiseur, les générateurs aléatoires et le compteur après la première étape, puis toutes les cinq étapes et à la fin. Conserver les empreintes affichées séparément. Seules les sauvegardes de confiance doivent être rechargées. Pour une reprise manuelle autorisée, ajouter --resume DOSSIER EMPREINTE avec une nouvelle session et le même environnement. Conserver une copie indépendante vérifiée avant toute suppression. Le volume du pod reste lié à celui-ci.

Le rapport validation.json compare la perte moyenne par exemple sur les 72 exercices de validation avant et après le pilote. Une baisse ne certifie aucune maîtrise. Les 72 exercices réservés ne participent ni aux gradients ni au calcul de cette perte.
