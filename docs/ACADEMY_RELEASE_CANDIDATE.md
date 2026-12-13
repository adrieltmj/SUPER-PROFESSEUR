# ACADEMY — dossier de qualification de la première version

Statut : candidate à une première version locale, non certifiée pour la production publique. Le noyau reste en version 0.22.0.

## Validation de référence

- Commit testé : 793a5b8f3429937eb2ebf200765054e6d2fb3b6c
- GitHub Actions : https://github.com/adrieltmj/SUPER-PROFESSEUR/actions/runs/49098364447
- Python 3.11, 3.12, 3.13 et Docker : quatre tâches réussies.
- Python : 482 tests réussis (journal Python 3.12).
- JavaScript : vérifications de syntaxe et tests de prévisualisation et synthèse vocale réussis.
- Chromium : parcours inscription, connexion, dialogue documentaire, atlas, laboratoire, reproduction, déconnexion ; vérification d'absence de débordement horizontal sur les écrans testés et d'erreurs JavaScript.
- Captures : https://github.com/adrieltmj/SUPER-PROFESSEUR/actions/runs/49098364447/artifacts/16669925841
- Archive des captures SHA-256 vérifiée : 65e8ac869a56108a0c51b7e1a5462652e108be8b18335f8d7e268d44fc915a81.
- Le contrôle de synthèse vocale utilise des doubles de test ; aucun son réel ni appareil physique n'a été qualifié.

## Finition après inspection

Traduction des quatre hypothèses de calcul dans la présentation française, affichage des entrées effectivement enregistrées séparément de la courbe interactive. Le contenu canonique et son empreinte restent inchangés. Les tests du nouveau commit doivent être réussis avant intégration.

## Démarrage local

Python 3.11 ou ultérieur, depuis la racine du dépôt :
```sh
python -m pip install '.[test]'
python -m uvicorn super_professeur.main:app --host 127.0.0.1 --port 8000
```
Ouvrir http://127.0.0.1:8000/academy. Pour un environnement déjà muni de Docker : `docker compose up --build`.

## Limites et critères de diffusion

L'interface est un accès local aux fonctionnalités existantes, sans certification de l'intelligence générale ni validation scientifique indépendante. Le corpus initial contient dix concepts. Le dialogue est spécialisé. Le contexte mathématique facultatif peut subsister après une fermeture ou une suppression non confirmée. Pas de microphone, d'APK natif, de validation audio réelle, de qualification exhaustive multi-navigateurs, ni de déploiement public. Ne pas exposer publiquement sans audit de sécurité indépendant. Préserver les critères SAPIENS et ne pas promouvoir de candidat neuronal non qualifié.
