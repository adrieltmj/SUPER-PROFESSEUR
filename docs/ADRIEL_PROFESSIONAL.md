# ADRIEL 14B V3 · Ingénierie et expérimentation

Depuis la racine du dépôt, avec Python 3.10 ou plus récent, choisir un dossier de sortie neuf.

```sh
python -m tools.adriel_professional pro-v3
python -m unittest discover -s tests -p 'test_adriel*.py'
```

Le générateur reprend les 702 conversations du lot avancé et ajoute 20 situations. Le fichier candidate.jsonl contient les dialogues. Le manifeste de référence se trouve dans reports/adriel_professional.json.

Les huit exemples Python traitent des valeurs par défaut, des fermetures, de la transposition, des arrondis, des flux, de la réconciliation de versions, des écritures atomiques et des réservations SQLite. Les tests exécutent les extraits locaux, simulent une erreur de remplacement de fichier et lancent deux réservations concurrentes. Les cas d’architecture abordent la synchronisation hors ligne, la livraison des notifications, les migrations et les versions de barèmes.

Les huit situations scientifiques et de conception invitent à distinguer hypothèses et mesures. Six comportent des calculs contrôlés. Les expériences proposées restent à réaliser. Les solutions ouvertes nécessitent une relecture. Le filtre de séparation compare les énoncés normalisés et ne garantit pas l’absence de paraphrases. Ce générateur ne lance aucun apprentissage.
