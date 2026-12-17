# SUPER PROFESSEUR · Laboratoire local LOGOS

## Périmètre au 17 décembre 2026

Le laboratoire relie le [plan directeur](ROADMAP.md) aux contrôles techniques. Les 95 lignes L006–L100 restent ouvertes. Cinq validations locales sont déjà enregistrées. La première phase à qualifier est la phase 02. Une sortie numérique favorable ne modifie aucune case. Aucun résultat sur la qualité d’un LOGOS 14B entraîné n’est disponible.

| Travaux | Ce que le dépôt peut exécuter | Ce qui manque encore |
|---|---|---|
| L006 | Comparaison à l’empreinte historique, restauration dans un nouveau répertoire privé, relecture de chaque fichier, nettoyage en cas d’écart | Restauration de la sauvegarde V3 authentique et contrôle des adaptateurs |
| L007–L010 | Inventaire des fragments Safetensors, référence de dimensions, calcul de mémoire et de coût, chargement local vérifié, comparaison de réponses avec et sans outils | Choix de base, droits, révision, poids complets, tokenizer authentifié, corpus inédit et mesure réelle |
| L011–L020 | Audit des séquences enregistrées, regroupement anti-fuite des sources et familles, préparation corrective existante | Corpus diversifié et autorisé, revue de contenu, entraînement éventuel, bilan de rétention |
| L021–L035 | Appels d’outils bornés, corrections supervisées, statistiques par discipline, mesure différée des acquis | Réponses de modèle, scores de citation, essais pédagogiques et expertise humaine |
| L036–L045 | Connecteurs et quarantaine existants, nouveau rapport interactif hors ligne avec tableau et courbes | Services réels, index hybride, multimodalité, intégration 3D et interface native |
| L046–L065 | Budget persistant de session, comparaison appariée, contrôle des régressions et résultats par groupe | Tests physiques, distribution, isolation des comptes, apprentissage continu et examens externes |
| L066–L085 | Protocole numérique, comparaison de sept familles de fonctions, prévisions figées, détection des contre-exemples, contrôle du modèle constant | Veille, originalité, preuve formelle, validation empirique et réplication indépendante |
| L086–L095 | Journal transactionnel des plans, pause et reprise, dossier rejouable, exercices guidés | Planification autonome validée, tests de transfert et avis de spécialistes |
| L096–L100 | Décompte des 30 enquêtes, vérification des seuils, suivi des justificatifs | Campagne en aveugle, audit externe, compilation et qualification sur les quatre plateformes à l’étape finale |

## Installation et essai reproductible

Depuis la racine du dépôt, dans un environnement Python 3.11 ou 3.12 isolé. Le profil neuronal demande aussi les dépendances de l’option neural. Les fichiers JSON, le journal SQLite et la vue HTML peuvent contenir des données privées. Les conserver dans un répertoire privé hors du dépôt.

```sh
python -m pip install '.[test,science]'
python -m super_professeur.logos_lab --help
python -m super_professeur.logos_lab --output suivi.html view
python -m super_professeur.logos_lab --output protocole.json study examples/logos/protocol.json
H=$(python -c 'import json; print(json.load(open("protocole.json"))["commitment"])')
python -m super_professeur.logos_lab --output dossier.json evaluate examples/logos/contradiction.json "$H" protocole.json
D=$(python -c 'import json; print(json.load(open("dossier.json"))["dossier_sha256"])')
python -m super_professeur.logos_lab replay dossier.json "$D"
python -m super_professeur.logos_lab --output labo.html view --dossier dossier.json --commitment "$D"
```

Ouvrir le fichier HTML localement. Les fichiers de sortie doivent être nouveaux. L’exemple montre une série quadratique de 12 mesures de réglage, 10 de validation et 8 de contrôle. Les nombres sont synthétiques. Le fichier observations.json produit une erreur absolue moyenne inférieure à 10⁻⁹. Dans contradiction.json, une mesure augmente de 30 et le modèle est réfuté avec une erreur moyenne de 3,75. Le calcul des prévisions se fait sans accès aux huit valeurs de contrôle. Une campagne réelle doit confier les empreintes H et D à un tiers avant vérification. Les lire depuis le dossier sert uniquement à la démonstration. La reproduction stricte suppose les mêmes versions et le même environnement numérique.

## Sauvegarde et modèle

* `restore ARCHIVE DOSSIER_PRIVÉ` vérifie la [sauvegarde historique](LOGOS_V3_PREFLIGHT.md) avant toute extraction. Aucun fichier restauré n’est exécuté. Le script de migration seul ne fournit pas les poids.
* `profile` construit la structure du candidat sur le périphérique virtuel meta de PyTorch. `inspect BASE --qwen3` compare localement les poids aux huit SHA-256 publiés et à l’empreinte des dimensions. [Configuration](https://huggingface.co/Qwen/Qwen3-14B/blob/main/config.json), [fichiers](https://huggingface.co/Qwen/Qwen3-14B/tree/main), [révision des poids](https://huggingface.co/Qwen/Qwen3-14B/commit/f8c293defed9c6a8026291e8e7d780697e88d7af). La référence concerne une base possible, sans substitution de LOGOS.
* `verify BASE RÉFÉRENCE` exige un répertoire dédié sans liens symboliques, code distant, poids pickle, modèle quantifié ou adaptateur. La référence JSON indépendante contient origin, revision, rights_reference, parameters et files (nom de chaque fichier vers SHA-256, tokenizer et index inclus). Elle doit provenir d’une source fiable. L’outil ne vérifie pas l’identité de l’auteur du manifeste. Ne jamais créer la preuve à partir de la copie à contrôler. La plage de présélection proposée va de 13,5 milliards inclus à 15 milliards exclus. Le nombre exact doit correspondre au manifeste.
* `diagnose BASE RÉFÉRENCE --allow-inference --seed N --count 6 --seconds 600` exige un accord explicite. Le chargement est local avec contrôle du nombre de paramètres, des clés et des empreintes. Les mêmes questions synthétiques sont posées en logique, mathématiques, sciences, causalité et abstraction. Une réponse assistée peut faire un appel parmi six outils hors ligne. Les gains et pertes ne sont calculés que sur deux passages complets. Vérifier les appels réels dans tool_trace. Un modèle peut n’en faire aucun. Les questions synthétiques ne constituent pas un examen indépendant.
* `cost 14768307200` calcule les octets minimaux des poids. Pour simuler un coût, ajouter --tokens, --throughput en jetons/s mesurés et --price en coût horaire. Les limites de temps du programme sont coopératives et ne remplacent pas l’arrêt automatique côté fournisseur.

### Comparaison des stratégies

La référence Qwen3 proposée donne 443 tenseurs et 14 768 307 200 paramètres. En BF16, les poids seuls représentent 29 536 614 400 octets. En 8 et 4 bits, les bornes théoriques valent 14 768 307 200 et 7 384 153 600 octets. Ajouter les activations, les caches, les métadonnées et les ressources d’optimisation. Le vérificateur actuel traite les bases denses BF16, F16 ou F32. Les estimations de quantification ne prouvent pas la compatibilité avec une tablette.

Commencer par comparer une base autorisée avec et sans outils. Mesurer débit, qualité et mémoire. Envisager une adaptation seulement si les erreurs sont reproductibles sur des familles réservées. Un entraînement intégral demande un corpus de préentraînement, des mesures distribuées, des sauvegardes et un financement dont le projet ne dispose pas encore sous forme vérifiée. Aucun tarif ni temps d’entraînement n’est présumé. Une adaptation 7B n’est pas directement transférable à 14B.

## Corpus, sessions et preuves

* `audit ARCHIVE RAPPORT` lit uniquement corpus.jsonl et bridge/suite.json. Le contrôle vérifie l’empreinte et les engagements de séquences enregistrés, sans rejouer la tokenisation. La comparaison des patrons numériques remplace les suites de chiffres. Un recoupement demande un examen. Une absence de recoupement ne démontre pas l’indépendance sémantique.
* `split ENTRÉE` attend records avec id, source, family, prompt, answer, rights et reviewer. Les droits acceptés sont original, public-domain et licensed-approved. Les exemples connectés par la source, la famille ou le patron restent dans le même lot. Une diversité insuffisante bloque la séparation. L’opérateur doit vérifier les droits, les dates et les risques de fuite.
* `start SESSION QUESTION --calls 12 --seconds 300` crée un journal. `advance SESSION PLAN --allow-execution` consomme les étapes du tableau steps avec id, tool, arguments, depends_on et éventuellement correction. Les appels et corrections sont réservés avant exécution. Les commandes status, pause, resume et stop prennent le chemin de session. La pause prend effet entre les appels. Le délai continue pendant la pause. Une interruption sans résultat garde la réservation, bloque la reprise automatique et impose une inspection. Aucune machine n’est démarrée.
* `exam ENTRÉE` lit level, planned (identifiant vers groupe) et attempts (id, completed, accepted, cost, critical et confidence facultative). Pour N6, fournir aussi domain, human_correction, positive_claim, independently_reproduced et expert_reviewed. `transfer ENTRÉE` traite pairs avec learner, before, after, delayed et assisted. `review ENTRÉE` combine level4, citations_checked, citations_faithful, teaching et éventuellement previous_level4, level5, level6. Les évaluateurs externes fournissent les décisions. Les intervalles de Wilson sont indicatifs quand les exemples sont corrélés.
* `progress --evidence DOSSIER` rapproche chaque ligne du plan d’un éventuel fichier Lxxx.json et de sa pièce Lxxx.proof. Renseigner author, reviewer, revision, command, environment, threshold, measurement, date, weights, data, task_sha256, sha256 et accepted. L’empreinte de tâche provient de progress. Celle de la pièce se calcule sur ses octets. Les noms déclarés ne constituent pas une signature. Les cases restent sous contrôle humain.

## Vérifications locales

Linux Python 3.12, installation scientifique avec PyTorch CPU 2.9.1 et Transformers 4.57.6. Les 183 tests du périmètre CPU ont réussi, avec contrôle des 41 instruments. Deux tests neuronaux optionnels supplémentaires ont réussi. Le premier utilise de petits poids Qwen2 aléatoires générés localement sans apprentissage et vérifie les deux passages sur cinq questions. Le second vérifie les dimensions de Qwen3 sur meta. Aucun de ces essais ne mesure la qualité de LOGOS 14B. Le rapport HTML a été exercé dans Chromium à 360, 800 et 1 366 pixels de largeur. Les tests sur matériel physique et la CI hébergée restent à confirmer.
