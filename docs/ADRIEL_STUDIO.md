# ADRIEL · Atelier local

Dans le dépôt complet avec les dépendances du serveur installées, lancer depuis la racine

```sh
python -m uvicorn super_professeur.main:app --host 127.0.0.1 --port 8000
```

Ouvrir [ADRIEL](http://127.0.0.1:8000/adriel) sur le même appareil. Garder le serveur sur la boucle locale. Les simulations fonctionnent sans identification. Pour les exercices, utiliser un compte local du serveur. Un premier compte se crée via POST /auth/register dans [la documentation locale](http://127.0.0.1:8000/docs). Le jeton reste en mémoire dans la page et les résultats dans la base configurée par SP_DATABASE. La dernière réponse détermine le statut de chaque exercice. Le journal de trajectoires disparaît au rechargement. Les installations qui omettent le dossier tools ne disposent pas de cette interface.

## Veille et validation documentaire

```sh
python -m super_professeur.adriel_cycle --scan history:4
python -m super_professeur.adriel_cycle --queue
```

Utiliser la même base que le serveur. La première commande envoie uniquement le sujet du référentiel aux deux catalogues. Ajouter --rounds 3 pour trois passages espacés d’une heure dans le terminal ouvert. Maximum 24 passages, arrêt sur erreur signalée. Aucun service en arrière-plan installé. Les notices occupent la base documentaire limitée à 1 000 révisions. Les variations de titre pour un DOI sont signalées. Les deux catalogues peuvent décrire la même publication.

Après lecture du texte, contrôle des droits et confrontation des preuves, préparer une synthèse originale avec les champs suivants dans un fichier JSON. Remplacer les valeurs et confirmer les deux vérifications seulement après examen.

```json
{"reference":"ref-…","digest":"…","reviewer":"…","summary":"…","rights_checked":false,"evidence_checked":false}
```

```sh
python -m super_professeur.adriel_cycle --curate note.json
python -m super_professeur.adriel_cycle --restore note-IDENTIFIANT 1
```

La première commande retourne la clé de la note. La seconde ajoute une copie de la révision antérieure indiquée. Les conflits de titre bloquent une nouvelle validation. Les synthèses déjà publiées doivent être réexaminées manuellement si les sources évoluent. La vérification scientifique dépend du relecteur.

## Évaluation locale

```sh
python -m tools.athena_adriel --test
python -m unittest discover -s tests -p test_adriel_studio.py
python -m super_professeur.adriel_cycle --benchmark predictions.jsonl
```

La dernière commande nécessite le service Ollama local et SP_LOCAL_MODEL défini avec le nom exact d’un modèle installé. Elle envoie 72 questions numériques en série, écrit les réponses dans un nouveau journal et s’arrête à la première erreur de transport. Le score par objectif porte sur six disciplines au niveau 3. Vérifier séparément l’identité et la provenance des poids, le recouvrement avec l’entraînement et les conditions d’inférence. Les tests automatisés utilisent un fournisseur fictif. Aucun test de cette suite ne certifie les poids ni les capacités de recherche autonome.
