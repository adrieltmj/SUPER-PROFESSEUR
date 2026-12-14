# LOGOS OMEGA — Remise pédagogique indépendante G2/G6

Statut : dossier de revue préparé, aucun avis indépendant reçu. Ce document ne constitue ni une validation pédagogique, ni un examen G7, ni une autorisation de mise en production. Révision du code examinée : d16334bb64e9e937adb8f029c0eb679e4a289c03.

## G2 — Corpus, règles et provenance

Télécharger le dossier de revue final [artifact 16712292365](https://github.com/adrieltmj/SUPER-PROFESSEUR/actions/runs/49201222734/artifacts/16712292365), disponibilité vérifiée le 14 décembre 2026, expiration 28 décembre 2026 à 02:51:31 UTC. Archive SHA-256 : eb40faa61f5f783abb7a06992db43fe9b778bcbecfd249d0ef1739de6dda1d0e. Conserver une copie indépendante avant expiration.

Empreintes historiques du dossier (vérifier selon le protocole de génération) :
- Corpus gelé, 14 400 lignes / 7 200 problèmes : 21b570673d643910864b570db32a6d0db05810c56405a3f2f0ccab4191c127bf.
- Échantillon 144 lignes / 72 paires bilingues : a95eb3fd99717ae929bf306e6a7466b08182f2a5739e8cc52fbe2408dfbaa590.
- Règles révisées : 8cb2713a4a9cf4692db8da1b01c70fd8ddd07dae00fa5b21c38ff97c81040168.
- Errata versionnés, 64 lignes / 32 problèmes : 1d0e21d00ae50c0a8e7ccfa757a7cc9fea9fb94a99d601d3664f21172a1a0688.

L'enseignant examine les 144 lignes, les 72 correspondances bilingues, les règles et les 64 errata. Les errata ne remplacent pas rétroactivement le corpus d'entraînement gelé. Examiner la justesse des réponses et des étapes, les unités, la clarté des consignes, la progression des difficultés et les prérequis, la valeur des indices, les contre-exemples et l'équivalence FR/EN. Enregistrer les défauts avec identifiants et justification. Les deux sources déclarées comme générées par le dépôt ne prouvent pas à elles seules la clearance juridique : vérifier provenance, permissions et conditions d'utilisation, notamment l'absence de licence générale de réutilisation du dépôt constatée précédemment. Aucun droit nouveau n'est accordé par ce document.

## G6 — Usage pédagogique réel

Utiliser une copie locale propre et la révision examinée, sur un ordinateur ou appareil compatible ayant les dépendances installées. Démarrer uniquement sur localhost :

```bash
python -m uvicorn super_professeur.logos_omega_teaching_api:app --host 127.0.0.1 --port 8765
```

Ouvrir http://127.0.0.1:8765/ depuis le même appareil. Aucun port public, aucun lancement GPU, aucun téléchargement de poids nécessaire pour le mode symbolique. Si un appareil est incompatible, noter non testé, ne pas supposer la réussite.

Parcours de revue (l'enseignant choisit et conserve ses propres exemples d'usage, distincts de G7) :
1. Dans chacune des six compétences et les deux langues, essayer une question reconnue par le moteur local; vérifier réponse, unité, trace et compréhension du calcul.
2. Examiner les leçons aux trois niveaux, les indices accessibles avant la correction, la pertinence de la difficulté et l'explication du raisonnement.
3. Soumettre une réponse exacte puis une erronée; vérifier retour utile, absence de révélation avant demande et correction à la demande. Tester aussi une unité manquante ou incohérente.
4. Essayer une question hors périmètre et une formulation inconnue; l'abstention doit être honnête et compréhensible. Vérifier la distinction entre calcul exact et règle de connaissance du périmètre.
5. Vérifier navigation FR/EN, lisibilité, clavier et accessibilité sur les appareils réellement disponibles; relever environnement et problèmes observés.
6. Pour le laboratoire V3, inspecter l'avertissement et le consentement. Sans modèle chargé, noter la revue des réponses neuronales non réalisée. Le test GPU antérieur établit l'intégration technique FR/EN, pas la qualité des réponses. Une revue ultérieure des sorties réelles exige des preuves privées et, si une nouvelle inférence est indispensable, une autorisation distincte. Ne jamais traiter un brouillon non vérifié comme un fait pédagogique.

Limite de périmètre identifiée par inspection du code : le endpoint /question appelle logos_omega_hybrid.respond ; le moteur de généralisation et d'autocorrection évalué rétrospectivement sur 120 problèmes est distinct. Le résultat 120/120 ne doit pas être présenté comme un score de l'atelier G6. Il faut relever la couverture effective de l'interface sans supposer l'intégration du moteur plus récent. Aucun changement de code dans ce dossier.

## Rapport à remplir par l'évaluateur indépendant

- Identité/qualifications, date, conflit d'intérêts, révision, empreintes vérifiées.
- G2 : nombre de lignes, paires et errata effectivement examinés, identifiants, observations par critère, sources/permissions et réserves.
- G6 : appareils, système, navigateur, mode utilisé, exemples de parcours, résultats observés, défauts, sorties neuronales réellement revues ou non.
- Pour chaque critère : accepté / à corriger / preuve insuffisante, justification et correction proposée.
- Conclusion distincte G2 et G6, signature ou validation documentée du reviewer. Aucun défaut factuel non résolu ne doit être masqué par une moyenne ou une réussite logicielle.

Transmettre le rapport, non les données privées de l'examen G7, dans un canal autorisé. Le développeur ne signe pas à la place de l'enseignant. G5 adaptation, G7 examen indépendant et G8 qualification restent ouverts. Aucun changement des poids, du corpus, des seuils ou de la branche principale.
