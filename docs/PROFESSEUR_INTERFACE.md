# SUPER PROFESSEUR — Interface contextuelle

Cette version est du code HTML/CSS/JavaScript exécutable, pas une capture d'écran. Elle reprend le visuel d'accueil de la maquette fournie (illustration cosmique et coiffe isolées de l'image, navigation latérale, thème sombre, accents bleus). Les proportions s'adaptent à l'écran ; les instruments ne sont pas affichés à l'accueil. Le studio spécialisé existant reste accessible à `/studio`.

## Exécution immédiate sans serveur applicatif

Ouvrir `super_professeur/professeur_ui.html` dans un navigateur moderne. Les instruments locaux fonctionnent sans réseau, sans téléchargement de bibliothèques et sans modèle neuronal. Une page servie statiquement n'est pas un serveur SAPIENS. Sur Termux, si le navigateur refuse l'ouverture directe, placer le HTML dans un dossier privé, puis :

```sh
cd ~/professeur-interface
python -m http.server 8080 --bind 127.0.0.1
```

Ouvrir http://127.0.0.1:8080/professeur_ui.html (ou /SUPER-PROFESSEUR.html si le fichier porte ce nom). Ne pas ouvrir le serveur à Internet.

## Intégration dans le dépôt

Sur la branche d'intégration, le routeur `build_professeur_router` est monté par `create_app` et le HTML est inclus dans les données du paquet Python. Si vous utilisez l'archive de livraison plutôt que la branche, exécutez `python install_interface.py /chemin/vers/SUPER-PROFESSEUR` après avoir sauvegardé vos modifications locales. Le script refuse d'écraser des fichiers UI différents ou une architecture inattendue.

Depuis la racine du dépôt, dans l'environnement Python existant :

```sh
python -m uvicorn super_professeur.main:app --host 127.0.0.1 --port 8000
```

Ouvrir http://127.0.0.1:8000/ ou /professeur. Le bouton compte utilise `/auth/register`, `/auth/login`, `/auth/logout` ; les cours utilisent `/lessons` et `/lessons/{id}`. Le statut vérifie `/health`, non la disponibilité du modèle. Le point d'accès authentifié `/v1/professeur/dialogue` utilise les moteurs existants : calcul vérifié via `hybrid.answer_question`, corpus via `intelligence.teach`, puis fournisseur local explicitement configuré via `provider.generate` si les références manquent. Les brouillons neuronaux restent signalés non vérifiés ; sans fournisseur ni corpus, aucune réponse fictive n'est produite. La configuration de modèle existante n'est pas modifiée, aucun modèle n'est installé automatiquement. Les quatre derniers échanges sont transmis comme contexte borné. La réponse neuronale peut sélectionner un outil parmi huit identifiants autorisés avec une expression bornée ; aucune exécution de code ou de HTML généré. Si le modèle ne produit pas le format structuré attendu, le texte non vérifié reste affiché sans outil.

## Essais à reproduire

- `Calcule (12 + 8) * 3` → 60 ; `3/0` est refusé.
- `Calcule la dérivée de f(x) = x² sin(x)` → 2 × x × sin(x) + x^2 × cos(x). Bouton Graphique : fonction et dérivée.
- `Explique la loi de Newton avec un tableau` → masse 5 kg, force 20 N, accélération 4 m/s². Modifiez la masse à 10 kg → 2 m/s². Annotations possibles.
- `Montre-moi un modèle 3D du cœur humain` → maillage pédagogique simplifié, rotation, zoom, notions anatomiques générales. Pas un atlas médical.
- `Ouvre un tableau blanc` → stylo, formes, couleurs, annulation, export PNG.
- `Montre un cube en 3D` → cube, pyramide, tétraèdre, rotation et zoom.
- `Tableau de mesures` → statistiques descriptives recalculées.
- `Ouvre un éditeur de code` → brouillon exportable, aucune exécution.

## Sécurité et limites

Interface locale, même origine, jeton en mémoire seulement, contenu affiché par textContent, expressions analysées sans eval, CSP à empreintes. Aucun accès Internet ni API payante ajouté ; dictée optionnelle dépend du navigateur et nécessite une confirmation car un service externe peut intervenir. L'historique et les outils sont en mémoire pendant la session ; les éléments interactifs restent en mémoire lors du changement de discussion. L’historique permet recherche, reprise, renommage, export JSON du dialogue et suppression avec confirmation. L’export ne conserve pas les dessins ni les réglages des outils. Connexion, déconnexion et expiration du jeton réinitialisent l’espace de session ; aucun stockage permanent des discussions. Les plafonds de 24 discussions et 60 échanges par discussion protègent la mémoire du navigateur. Exportez les brouillons et dessins utiles. La sélection locale est déterministe et limitée aux intentions reconnues ; la sélection par modèle est intégrée mais dépend de sa capacité à produire le format. Les modèles 3D sont des maillages schématiques, pas des modèles arbitraires générés à la demande. La dérivation locale traite une grammaire limitée à une variable et aux opérations indiquées, sans certification des domaines. Les outils arithmétiques locaux utilisent les nombres JavaScript, pas une arithmétique symbolique exacte générale. Le bouton « Rechercher » invite à saisir un sujet ; aucune recherche web autonome n'est activée. L'interface est une application web responsive, pas un APK.

## Vérifications locales effectuées

`python -m pytest -q tests/test_professeur_ui.py` : 6 tests réussis sur le routeur et ses contrats, avec doubles explicites des moteurs et de l'authentification. `python tests/browser_check.py` : interactions réelles Chromium avec HTML chargé en mémoire et CSP par empreinte, trois tailles d'écran, calcul, dérivation et graphe, Newton, dessin, statistiques, deux visualiseurs 3D, éditeur, historique et sélection d'outil via transport API simulé. Le navigateur de test interdit les navigations locales directes (politique de l'environnement), d'où l'utilisation de chargement HTML en mémoire. Aucun poids SAPIENS réel, aucun appareil Android physique et aucune suite historique complète n'ont été testés. Aucune compilation APK, aucun entraînement, aucune activation RunPod, aucun workflow CI déclenché.

## Mise à jour de continuité des discussions

6 tests du routeur réussis en 0,35 s, scénario Chromium enrichi réussi : conservation du brouillon et de l’état de la calculatrice, masquage réversible, recherche, renommage, export JSON vérifié, suppression et nettoyage à la déconnexion. Le transport API reste simulé dans le navigateur de test. Le visuel d’accueil n’est pas modifié. La qualification des poids réels et du matériel Android reste à réaliser.
