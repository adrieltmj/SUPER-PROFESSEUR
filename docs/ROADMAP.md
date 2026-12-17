# Plan directeur : 15 programmes / 150 chantiers

Chaque programme compte dix chantiers. Le registre /engines distingue implemented, prototype, contract_only et planned. Ne pas confondre un contrat avec une capacité.

FOUNDATION : dépôt, charte, architecture, API, stockage, conteneur, identité, sécurité, CI, documentation.
SAPIENS : modèles, raisonnement, contexte, disciplines, maths, logique, décomposition, planification, routage, évaluation.
ALEXANDRIA : acquisition, publications, livres autorisés, nettoyage, taxonomie, vecteurs, graphe, recherche, licences, actualisation.
ATHENA : diagnostic, personnalisation, curriculum, méthode socratique, expérimentation, projets, explication, erreurs, difficulté, consolidation.
MNEMOSYNE : mémoire courte, longue, historique, compétences, lacunes, répétition, acquis, suivi, confidentialité, synchronisation.
SOCRATES : exercices, examens, autonomie, correction, erreurs, raisonnement, pratique, mesure, validation, portfolio.
HEPHAESTUS : programmation, maths, physique, chimie, mécanique, électronique, robotique, ingénierie, biologie, isolation.
PROMETHEUS : recherche, publications, veille, problèmes ouverts, hypothèses, interdisciplinarité, expériences, solutions, reproduction, rapports.
NEWTON : calcul, modélisation, physique, optimisation, relations, méthodes, matériaux, technologies, preuves, reproductibilité.
VERITAS : sources, hallucinations, maths, expériences, contradictions, biais, incertitude, indépendance, experts, registre.
EVOLUTION : collecte, erreurs, pédagogie, datasets, entraînement, spécialisation, rétention, tests, rollback, cycle.
ARGUS : reconnaissance vocale, synthèse, vision, schémas, vidéos, documents, tableau, 3D, langues, temps réel.
TITAN : sélection, pipeline, 1B, 3B, 8B, 14B, 32B, 70B, experts, optimisation (tailles à confirmer par benchmarks).
AEGIS : web, Android, iOS, Windows, Linux/macOS, hors ligne, distribué, ressources, sécurité, déploiement.
HUMANITY : université, recherche, communauté, collaboration, bibliothèque, patrimoine, formation, partenariats, autonomie, audit.

## Critère de sortie de FOUNDATION
API testée, identité et isolation vérifiées, migrations et persistance vérifiées, conteneur démarré en CI, documents et limites explicites. La sécurité de production reste une étape ultérieure et nécessite un audit.

## SUPER PROFESSEUR — LOGOS 14B — Chercheur scientifique autonome de niveau 6

Version du 17 décembre 2026 · Référence de départ [e0467be](https://github.com/adrieltmj/SUPER-PROFESSEUR/commit/e0467bea4ae765fe0aa110d5d9165dbf8ae3f735).

**Mission.** À partir d’une question ouverte, construire une enquête, en contrôler les coûts, confronter des hypothèses aux faits, faire reproduire les résultats puis apprendre à une personne à refaire et à critiquer la démarche. L’autonomie visée concerne des recherches numériques dans des domaines explicitement qualifiés. Une découverte originale reste incertaine.

**Lecture du registre.** Les lignes L001 à L100 détaillent les travaux à réaliser ou à confirmer pour cette cible. Elles recoupent les 150 chantiers historiques ci-dessus. Ne pas additionner les deux décomptes. Les autres tailles de modèle restent des options de comparaison. 14B désigne la cible du modèle, sans présumer de la disponibilité des poids ni du niveau atteint.

**Point de départ.** Le [catalogue](../super_professeur/scientific_tool_registry.py) déclare 41 instruments. L’[orchestrateur](../super_professeur/scientific_orchestration.py) gère des plans hors ligne de 1 à 12 étapes, les dépendances, une correction fournie par l’opérateur et un journal avec empreinte. La [qualification CPU](../.github/workflows/scientific-cpu.yml) fournit un point d’intégration. Ces constats de lecture laissent ouvertes la validation en exécution, la qualification neuronale et l’évaluation externe.

**Ordre de travail.** Commencer par L001 à L005. Chaque phase dépend de la validation intégrale de la précédente. Dans une phase, les tâches indépendantes peuvent avancer ensemble. Pour chaque case, consigner responsable, version du code et des poids concernés, données, commande, environnement, mesure, seuil fixé avant essai, lien vers la preuve et avis du vérificateur. Une case vide signifie que la preuve reste à réunir ou à revoir. En cas de régression, rouvrir les cases concernées et suspendre les validations dépendantes. Ne jamais compter un essai absent comme une réussite.

[Bilan CPU de la phase 01](PHASE_01.md) · [Matrice des chantiers](PHASE_01_MATRIX.md)

### Niveau 4 — Intelligence professionnelle

#### 01 · FOUNDATION, SAPIENS et AEGIS — Établir la référence

- [x] **L001** Rapprocher les 150 chantiers historiques des 15 programmes de /engines, du code et des tests. Fournir la matrice des écarts et relier chaque entrée aux lignes L concernées.
- [x] **L002** Rejouer les 41 instruments sur cas valides et invalides. Publier les résultats individuels, dépendances manquantes et exclusions.
- [x] **L003** Tester les plans de 0, 1, 12 et 13 étapes, les cycles, les permissions et le refus du réseau. Vérifier qu’un plan refusé ne produit aucun effet.
- [x] **L004** Provoquer une panne, une correction, un blocage en cascade et une altération du journal. Contrôler tentatives, statuts et empreintes.
- [x] **L005** Intégrer ces contrôles à la qualification CPU et reproduire le bilan sur installation propre. Archiver le premier rapport de référence.

#### 02 · LOGOS et TITAN — Identifier et mesurer le modèle

[Laboratoire local, preuves disponibles et limites](LOGOS_LAB.md) · [Exemples reproductibles](../examples/logos)

- [ ] **L006** Inventorier LOGOS V3, adaptateurs et sauvegardes privées. Restaurer une copie isolée et comparer toutes les empreintes avant toute migration.
- [ ] **L007** Établir la fiche du candidat 14B. Vérifier provenance, droits, architecture, paramètres totaux et actifs, contexte, tokenizer et compatibilité des poids.
- [ ] **L008** Comparer adaptation d’une base autorisée et entraînement propre. Documenter données nécessaires, coût maximal et décision de faisabilité.
- [ ] **L009** Charger le candidat en lecture seule. Prouver par les traces que les réponses proviennent des poids identifiés, sans substitution silencieuse.
- [ ] **L010** Exécuter un diagnostic SAPIENS sur questions inédites avec modèle seul puis avec outils. Conserver réponses brutes, erreurs, mémoire, latence et coût.

#### 03 · ALEXANDRIA et PROMETHEUS — Constituer le corpus

- [ ] **L011** Définir une couverture par langue, discipline, difficulté et type de raisonnement. Rapporter les lacunes en français et dans les autres langues retenues.
- [ ] **L012** Recenser articles, manuels, exercices, preuves, code et jeux de données autorisés. Bloquer toute entrée sans origine ni droits établis.
- [ ] **L013** Extraire textes, équations, tableaux et unités. Comparer un échantillon annoté aux originaux et corriger les pertes.
- [ ] **L014** Filtrer données privées, doublons, contenus corrompus et consignes incorporées. Tester la quarantaine avec des exemples contrôlés.
- [ ] **L015** Séparer apprentissage, réglage et examen par source, famille de problèmes et date. Sceller les jeux et rechercher les fuites par similarité.

#### 04 · EVOLUTION et LOGOS — Améliorer les poids sous contrôle

- [ ] **L016** Créer des exemples corrigés de résolution, d’explication, d’abstention et d’appels d’outils. Faire relire un échantillon par discipline.
- [ ] **L017** Préparer un essai réduit avec plafond de temps et de dépense, arrêt en cas d’inactivité, sauvegarde et reprise testée. Exiger une autorisation avant calcul payant.
- [ ] **L018** Si nécessaire, adapter le modèle sur corpus scientifique puis sur instructions. Comparer chaque version au témoin à budget égal et justifier toute étape omise.
- [ ] **L019** Évaluer les préférences sur exactitude, pédagogie et aveu d’incertitude. Vérifier qu’une réponse persuasive mais fausse perd face à une réponse étayée.
- [ ] **L020** Mesurer oubli, biais et régressions. Archiver le candidat, restaurer la version antérieure et vérifier que ses résultats de référence reviennent.

#### 05 · SAPIENS et VERITAS — Fiabiliser le raisonnement

- [ ] **L021** Décomposer les questions en données, contraintes, inconnues et sous-problèmes. Tester les énoncés incomplets et contradictoires.
- [ ] **L022** Router chaque tâche vers calcul exact, raisonnement logique, recherche ou simulation. Mesurer les erreurs de sélection sur cas masqués.
- [ ] **L023** Valider schémas d’entrée, unités, sorties et erreurs des outils. Refuser une réponse dont la preuve dépend d’un appel échoué.
- [ ] **L024** Calibrer la confiance sur un jeu distinct. Publier erreurs par tranche de confiance, taux de couverture et abstentions injustifiées.
- [ ] **L025** Construire un profil vérifiable des compétences et limites du modèle. Tester qu’il déclare correctement les outils indisponibles et les actions réellement exécutées.

#### 06 · ATHENA, SOCRATES et MNEMOSYNE — Enseigner pour rendre autonome

- [ ] **L026** Diagnostiquer prérequis et idées fausses. Comparer le diagnostic à une correction humaine sur copies anonymisées.
- [ ] **L027** Générer cours, exemples, questions socratiques et indices gradués. Vérifier exactitude et adaptation à plusieurs niveaux.
- [ ] **L028** Créer des exercices inédits avec corrigé vérifié et barème. Mesurer l’accord de correction avec des enseignants.
- [ ] **L029** Personnaliser la révision espacée et la mémoire des acquis. Tester consentement, séparation des comptes, export et effacement.
- [ ] **L030** Mesurer avant, après et à distance la résolution sans assistance de problèmes de transfert. Documenter les progrès et les échecs par groupe.

#### 07 · HEPHAESTUS, NEWTON et AEGIS — Qualifier le niveau 4

- [ ] **L031** Évaluer algèbre, analyse, logique, statistiques et démonstrations sur références cachées. Vérifier les résultats avec un second calcul.
- [ ] **L032** Tester physique, ingénierie et calcul numérique sur problèmes à solution connue. Mesurer erreur, stabilité et respect des unités.
- [ ] **L033** Exécuter le code proposé en environnement isolé avec quotas et tests cachés. Vérifier l’arrêt et l’absence d’accès non autorisé.
- [ ] **L034** Évaluer synthèse documentaire, citations et explication en aveugle. Relier chaque affirmation contrôlable au passage utilisé.
- [ ] **L035** Faire signer le bilan N4 par discipline avec scores, intervalles, incidents et domaines exclus. Bloquer le passage si un critère N4 échoue.

### Niveau 5 — Intelligence générale avancée dans les domaines évalués

#### 08 · PROMETHEUS et ALEXANDRIA — Rechercher et actualiser les connaissances

- [ ] **L036** Qualifier les connecteurs bibliographiques sur réponses archivées puis, avec autorisation réseau, sur sources réelles. Tester indisponibilité et limitation de débit.
- [ ] **L037** Combiner recherche lexicale, vectorielle et graphe de concepts. Mesurer rappel et précision sur questions annotées.
- [ ] **L038** Distinguer métadonnées, résumé et texte intégral. Afficher la portée exacte des documents consultés et les passages justificatifs.
- [ ] **L039** Relier versions, corrections, rétractations et sources contradictoires. Invalider les conclusions affectées lors d’une mise à jour simulée.
- [ ] **L040** Programmer une veille limitée aux sources autorisées avec cache, journal et arrêt. Vérifier que toute nouvelle connaissance reste en quarantaine avant validation.

#### 09 · ARGUS et OMEGA — Comprendre et manipuler plusieurs formats

- [ ] **L041** Comparer lecture de PDF, photographies de tableaux, graphiques et schémas aux annotations humaines. Signaler toute donnée illisible.
- [ ] **L042** Tester dialogue vocal, transcription des nombres, symboles et unités, synthèse et traduction. Demander confirmation en cas d’ambiguïté critique.
- [ ] **L043** Relier vidéo et observations à des repères temporels. Vérifier les mesures sur séquences de référence.
- [ ] **L044** Intégrer sur demande calculatrice, tableau de mesures, éditeur de code et dessin technique. Tester export et réouverture sans perte de précision.
- [ ] **L045** Synchroniser représentations 3D, animations et équations. Vérifier échelle, trajectoires, navigation tactile, panneaux redimensionnables et accessibilité.

#### 10 · TITAN et ATLAS — Adapter le calcul aux appareils

- [ ] **L046** Détecter CPU, accélérateur, mémoire et énergie au démarrage. Vérifier le repli sur profil sûr en cas de ressources insuffisantes.
- [ ] **L047** Comparer quantification, cache et longueur de contexte au modèle de référence. Documenter la perte de qualité et la mémoire maximale par appareil.
- [ ] **L048** Séparer fonctions locales, mode hors ligne et services distants. Couper le réseau en cours de tâche et vérifier la conservation du travail.
- [ ] **L049** Tester calcul distribué, reprise après panne, reconnexion authentifiée et dédoublonnage. Vérifier qu’aucun calcul facturable ne redémarre seul.
- [ ] **L050** Éprouver les plafonds de temps, mémoire, énergie, jetons et argent. Simuler l’inactivité et vérifier l’arrêt effectif ainsi que le relevé des coûts.

#### 11 · LOGOS et SAPIENS — Généraliser et corriger

- [ ] **L051** Composer des tâches inédites mêlant plusieurs disciplines. Comparer au meilleur système spécialisé disponible sur les mêmes données.
- [ ] **L052** Maintenir objectifs et sources sur une enquête longue. Mesurer les contraintes oubliées après interruption et reprise.
- [ ] **L053** Produire plusieurs stratégies indépendantes et les classer selon qualité attendue et coût. Comparer au choix d’une stratégie unique.
- [ ] **L054** Diagnostiquer une erreur et proposer une correction structurée. La faire revalider avant exécution et arrêter après épuisement du budget de tentatives.
- [ ] **L055** Tester questions insolubles, hypothèses trompeuses et changements de contexte. Mesurer détection, demande de précision et refus justifiés.

#### 12 · EVOLUTION et MNEMOSYNE — Apprendre sans dérive

- [ ] **L056** Séparer mémoire personnelle, index documentaire et poids. Vérifier qu’un import documentaire ne modifie ni les poids ni un autre compte.
- [ ] **L057** Regrouper les erreurs récurrentes et proposer des leçons correctives. Rejouer des variantes inédites après correction.
- [ ] **L058** Vérifier la provenance et l’indépendance des preuves avant promotion d’un fait. Tester le rejet de sources circulaires.
- [ ] **L059** Versionner connaissances, jeux et modèles. Retirer un fait erroné et retrouver les rapports ainsi que les réponses à réexaminer.
- [ ] **L060** Comparer chaque mise à jour à la référence sur tâches anciennes et nouvelles. Tester le retour arrière automatique en cas de dégradation.

#### 13 · VERITAS et HUMANITY — Qualifier le niveau 5

- [ ] **L061** Confier à un évaluateur séparé des familles de questions jamais vues. Sceller les réponses avant ouverture des corrigés.
- [ ] **L062** Mesurer la robustesse aux reformulations, langues, données manquantes et changements de distribution. Publier le pire groupe.
- [ ] **L063** Comparer modèle seul, recherche seule et chaîne complète. Quantifier la contribution des outils et le coût par tâche résolue.
- [ ] **L064** Tester confidentialité, documents trompeurs, interruptions et épuisement des budgets. Examiner chaque incident et vérifier les corrections.
- [ ] **L065** Faire auditer les scores N5, les échecs et la transférabilité. Signer une décision limitée aux domaines éprouvés avant le passage à la recherche autonome.

### Niveau 6 — Recherche scientifique autonome sous mandat

#### 14 · GENESIS et PROMETHEUS — Choisir une question scientifique

- [ ] **L066** Définir les domaines numériques autorisés, les actions exclues et les motifs d’arrêt. Tester le refus d’une mission hors périmètre.
- [ ] **L067** Extraire des problèmes ouverts de publications contradictoires ou incomplètes. Relier chaque lacune à des références vérifiables.
- [ ] **L068** Rechercher les antériorités par synonymes, équivalences mathématiques et méthodes proches. Tester le repérage de résultats déjà publiés.
- [ ] **L069** Classer les questions par intérêt, faisabilité, données disponibles et coût. Conserver les motifs de sélection et de rejet.
- [ ] **L070** Transformer la question retenue en protocole daté avec variables, hypothèse nulle, prédictions, seuils de réfutation et budget.

#### 15 · GENESIS et NEWTON — Formuler et réfuter des hypothèses

- [ ] **L071** Générer plusieurs modèles concurrents et un témoin simple. Exiger une prédiction qui les distingue.
- [ ] **L072** Rechercher des relations par régression symbolique sur données d’apprentissage. Tester PySR et Julia en environnement isolé et consigner les graines.
- [ ] **L073** Contrôler dimensions, symétries, invariants, cas limites et domaine de définition. Écarter les formules incohérentes.
- [ ] **L074** Pour les conjectures mathématiques, chercher des contre-exemples puis vérifier les preuves avec un assistant formel lorsque possible. Conserver le statut de conjecture si la preuve manque.
- [ ] **L075** Classer les candidats par erreur hors échantillon, parcimonie et sensibilité au bruit. Garder le jeu final inaccessible à la sélection.

#### 16 · COSMOS et HEPHAESTUS — Concevoir et exécuter les expériences numériques

- [ ] **L076** Choisir témoins, taille d’échantillon, puissance et analyses statistiques avant observation. Archiver le protocole verrouillé.
- [ ] **L077** Valider les simulateurs sur solutions analytiques ou jeux de référence. Démontrer convergence du maillage et du pas de temps.
- [ ] **L078** Planifier les expériences suivantes selon l’information attendue. Comparer au tirage aléatoire sous le même budget.
- [ ] **L079** Isoler les exécutions et enregistrer versions, paramètres, données, graines, ressources et sorties brutes. Reprendre une expérience interrompue sans duplication.
- [ ] **L080** Tester les prédictions sur observations réservées. Distinguer résultat simulé, mesure réelle et validation empirique encore nécessaire.

#### 17 · VERITAS — Confronter les résultats aux objections

- [ ] **L081** Calculer tailles d’effet, incertitudes, erreurs numériques et correction des comparaisons multiples. Vérifier les calculs sur données synthétiques connues.
- [ ] **L082** Tester explications alternatives, variables confondantes et hypothèses causales. Restreindre la conclusion si les données ne permettent qu’une association.
- [ ] **L083** Organiser une critique indépendante avec accès aux données brutes. Archiver objections, réponses et désaccords non résolus.
- [ ] **L084** Reproduire sur une seconde machine puis avec une implémentation indépendante. Comparer les écarts aux tolérances préenregistrées.
- [ ] **L085** Attribuer un statut justifié à chaque conclusion, y compris réfutée ou indéterminée. Conserver résultats négatifs et limites de généralisation.

#### 18 · SAPIENS et AEGIS — Piloter une enquête autonome

- [ ] **L086** Relier le modèle au planificateur par un format vérifié. Tester le passage question, bibliographie, hypothèses, expérience, critique et rapport.
- [ ] **L087** Enchaîner les plans bornés avec état persistant et budget global. Vérifier qu’un nouveau plan ne remet pas les limites à zéro.
- [ ] **L088** Réviser les hypothèses après échec sans modifier rétroactivement les critères. Versionner les écarts au protocole et réserver de nouvelles données si nécessaire.
- [ ] **L089** Tester arrêt manuel, panne, absence de progrès et demande de décision humaine. Vérifier la suspension avant toute dépense ou action externe hors mandat.
- [ ] **L090** Rejouer une enquête complète depuis le journal. Distinguer décisions autonomes, interventions humaines, étapes manquantes et résultats obtenus.

#### 19 · HUMANITY et ATHENA — Transmettre et faire vérifier

- [ ] **L091** Générer un rapport avec références, méthodes, résultats, incertitudes et limites. Contrôler chaque chiffre contre les sorties brutes.
- [ ] **L092** Assembler un dossier reproductible avec données redistribuables, code, dépendances et procédure. Faire exécuter la procédure par un tiers.
- [ ] **L093** Produire trois parcours, débutant, universitaire et expert. Contrôler que les simplifications préservent les hypothèses essentielles.
- [ ] **L094** Demander à un apprenant de reproduire le résultat puis de modifier un paramètre et d’expliquer l’effet sans assistance. Évaluer avec un barème indépendant.
- [ ] **L095** Soumettre le dossier à des spécialistes pour examen de validité et d’originalité. Préparer les correctifs et conserver toute publication sous autorisation humaine.

#### 20 · OMEGA, AEGIS et VERITAS — Qualification finale

- [ ] **L096** Faire exécuter la campagne N6 en aveugle sur questions ouvertes, résultats connus cachés et impasses. Comptabiliser toutes les tentatives et aides.
- [ ] **L097** Auditer licences, confidentialité, isolation, mises à jour signées, restauration et documentation des limites. Fermer les incidents critiques.
- [ ] **L098** À l’étape finale seulement, compiler les candidats Android tablette, Windows, Linux et macOS. Tester sur appareils physiques installation, charge, mode dégradé et retour arrière.
- [ ] **L099** Faire examiner les preuves N4 à N6 par un comité indépendant. Publier en interne la décision par domaine, les réserves, les coûts et la date de réévaluation.
- [ ] **L100** Geler la version qualifiée, les rapports et les procédures de surveillance. Simuler une régression après livraison et retirer la qualification affectée.

### Décisions de qualification proposées

Ces seuils internes sont des propositions à fixer avant les campagnes. Les niveaux 4 à 6 appartiennent au projet. Ils ne constituent pas une certification universelle. La clôture de 100 % des lignes exige les preuves prévues, y compris celles des essais négatifs.

| Passage | Épreuve minimale proposée | Décision |
| --- | --- | --- |
| N4 · L001–L035 | 100 cas inédits par discipline, barème indépendant et réponses attendues fixées à l’avance | Au moins 90 % de réussites par discipline et 95 % de citations fidèles sur les affirmations documentaires. Gain pédagogique positif sur le test différé par rapport au prétest. |
| N5 · L036–L065 | 100 missions inédites réparties sur au moins 5 familles interdisciplinaires, avec variantes et interruptions | Au moins 85 % de réussites globales et 80 % dans chaque famille. Perte maximale de 2 points au contrôle N4, tout en conservant les seuils N4. |
| N6 · L066–L100 | 30 enquêtes dans au moins 3 domaines, dont 10 réplications cachées, 10 questions ouvertes et 10 impasses connues | Au moins 27 dossiers complets sans correction humaine du raisonnement, 9 réplications conformes sur 10 et 10 impasses reconnues sur 10. Toute conclusion positive retenue exige reproduction indépendante et examen expert. |

**Règles communes.** Compter une tâche interrompue ou une abstention injustifiée comme un échec. Une abstention motivée sur un problème indéterminé peut être correcte selon le barème initial. Rapporter les effectifs, les intervalles de confiance à 95 % et les coûts, y compris les échecs. Aucun dépassement de mandat, fuite de données, preuve fabriquée ou incident critique ouvert n’est admissible. Une intervention de sécurité reste toujours possible et doit être consignée.

**Portée d’une décision N6.** Une enquête rigoureuse peut conclure à l’absence de résultat. Pour revendiquer une découverte, exiger en plus une recherche d’antériorité documentée, la validation propre à la discipline et une expertise indépendante de la nouveauté. Un résultat numérique seul ne suffit pas à établir une nouvelle loi physique. Toute extension à un autre domaine exige une campagne dédiée.
