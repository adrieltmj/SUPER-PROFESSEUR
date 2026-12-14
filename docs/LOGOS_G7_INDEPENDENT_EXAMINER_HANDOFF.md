# LOGOS OMEGA G7 — Guide de remise à un évaluateur indépendant

Statut : protocole prêt pour réception d'un examen externe, examen non fourni et non exécuté. Ce document ne contient aucune question, aucune réponse et aucun corpus d'examen. Il ne modifie ni les poids, ni le barème, ni les critères de certification.

## 1. Mandat et séparation des responsabilités

L'évaluateur extérieur conçoit et valide les problèmes sans participation du développeur du modèle, contrôle leur nouveauté et garde le corrigé hors du dépôt public, de l'environnement GPU et des échanges de développement. Déclarer les auteurs, leurs conflits d'intérêts, la provenance et les droits d'utilisation, la date du gel et la méthode de vérification sémantique. Conserver les preuves et les empreintes avant toute inférence. L'absence de doublon détectée par un programme ne prouve pas l'absence de contamination du préentraînement ni l'indépendance humaine. Ne pas réutiliser les questions publiées, les diagnostics internes ou les données d'entraînement. Aucun ajustement du modèle ou du barème après consultation de l'examen.

## 2. Périmètre et format

Entre 1 200 et 6 000 problèmes distincts au total. Au minimum 100 par combinaison domaine/langue, 12 cellules, langues fr et en. Pas de traduction d'un même problème pour doubler les effectifs.

| Domaine (clé exacte) | Paramètres, dans l'ordre | Unité finale |
|---|---|---|
| linear_equation | a,b,c pour ax+b=c, a non nul | aucune |
| mean | 2 à 16 valeurs | aucune |
| fraction_addition | deux fractions | aucune |
| kinetic_energy | masse (kg), vitesse (m/s), positives | J |
| rectangle_area | deux dimensions positives en mètres | m² |
| ohm_law | résistance et courant positifs, tension recherchée | V |

questions.json : liste d'objets contenant exactement id, domain, language, prompt, parameters. Les paramètres sont des entiers ou des chaînes rationnelles exactes conformes au solveur. Le prompt décrit le même problème, dans la langue déclarée, sans réponse ni indices donnant le résultat; longueur maximale 2048 caractères. Le champ id est le résultat de logos_omega_foundation.digest sur l'objet {domain, language, prompt, parameters}, sans id. Cette fonction utilise JSON UTF-8 trié, ensure_ascii=False et séparateurs compacts. L'évaluateur calcule et vérifie indépendamment le corrigé.

key.json : objet associant chaque id à une chaîne de réponse exacte, unité obligatoire pour les trois domaines physiques; longueur maximale 4096. Utiliser un scalaire entier, décimal exact ou fraction et l'unité prescrite. Les deux fichiers JSON doivent rester privés. Le code contrôle la cohérence arithmétique déclarée par deux chemins de calcul; la justesse sémantique du texte relève de l'évaluateur humain.

## 3. Gel hors ligne

Utiliser une copie propre du code de la branche d'intégration, révision de référence 5b15386a5e3551fd7492ddd4f21976c0140f67a2. L'évaluateur conserve les fichiers et leurs SHA-256 dans une garde indépendante. Sur sa machine, depuis la racine du dépôt, dans un dossier privé :

```bash
sha256sum questions.json key.json
python -m super_professeur.logos_omega_examiner seal \
  --questions questions.json --questions-sha256 "$QUESTIONS_SHA" \
  --key key.json --key-sha256 "$KEY_SHA" \
  --output-dir g7-sealed
sha256sum g7-sealed/seal.json g7-sealed/inference.json
```

Définir QUESTIONS_SHA et KEY_SHA aux empreintes réellement calculées. Le dossier de sortie doit être nouveau. Conserver seal.json, les fichiers privés et les empreintes hors du GPU; transmettre uniquement inference.json et son SHA-256 au responsable d'inférence. Le fichier transmis contient exclusivement id et prompt. Aucun corrigé, paramètre déclaré ou seal.json.

## 4. Inférence et restitution

Comparer le modèle de base et le candidat V3 figé sur chaque question, sans entraînement ni outils de résolution, protocole greedy 384 tokens. Identités imposées :
- Qwen/Qwen2.5-7B-Instruct, revision a09a35458c702b33eeacc393d103063234e8bc28.
- Base parameter SHA-256 5198a3cba1a6b77f4bc25c1a8eb155ce20cf9c73323bfce5870ac4dce39ac06e.
- V3 parameter SHA-256 55244418a8a5141679151d0c6785d7dae38ab476b769157976a7a5e6cfe6b7e8.
- V3 manifest SHA-256 81b1b1bc3cedf9b34f20429a2b2b76e24132a963586d41786b1a8193780f97c5.

Le moteur logos_omega_gpu_exam permet des lots contigus et leur fusion hors ligne; conserver les rapports et les empreintes de chaque lot. Ne pas exécuter sans budget distinct, environnement compatible et arrêt natif. Aucune sélection de lot selon les scores. Restituer base.json, candidate.json, report.json et l'empreinte du rapport final, sans publier les prédictions ou l'examen privé. L'évaluateur contrôle indépendamment l'authenticité de la provenance et du mode d'exécution; les hashes seuls ne la démontrent pas.

## 5. Notation hors ligne

```bash
python -m super_professeur.logos_omega_examiner grade-sealed \
  --questions questions.json --key key.json \
  --base base.json --candidate candidate.json \
  --seal g7-sealed/seal.json --seal-sha256 "$SEAL_SHA" \
  --report report.json --report-sha256 "$REPORT_SHA" \
  --output g7-grade.json
```

Définir SEAL_SHA à l'empreinte conservée avant inférence et REPORT_SHA à celle du rapport reçu. Sortie nouvelle. Le mode est neural_only; le score hybride connu de 120/120 ne s'y substitue pas.

Critères inchangés : au moins 90 % de bonnes réponses et borne inférieure de Wilson à 95 % d'au moins 0,80 dans chaque cellule; rétention globale des réponses initialement correctes d'au moins 95 %, sans cellule en baisse. Le dénominateur de rétention doit être non nul. Aucune promotion automatique. Le code ne certifie ni l'identité de l'examinateur ni l'indépendance de l'examen; une décision humaine documentée reste indispensable.

## 6. État et limites

G5 reste ouvert sur les deux cycles mesurés d'adaptation; la rétention neuronale du diagnostic étendu est de 24/26 (92,31 %). La sauvegarde privée a été restaurée et le test d'inférence externe a réussi selon la capture de l'opérateur; le XML original reste à récupérer. Les revues indépendantes G2 (droits/pédagogie) et G6 (pédagogie) restent ouvertes. G7 et G8 non acquis. Aucune nouvelle recette d'entraînement, aucune réduction de seuil, aucune dépense ou publication. Ce guide prépare uniquement la remise à un examinateur extérieur.
