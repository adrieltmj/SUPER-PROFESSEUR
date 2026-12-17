# Phase 01 · Matrice des 150 chantiers historiques

Le [point d’entrée /engines](../super_professeur/main.py) renvoie les 15 programmes de [contracts.py](../super_professeur/contracts.py). Le statut du programme ne certifie aucun des dix chantiers associés. Le rattachement L proposé renvoie au [plan](ROADMAP.md). Un lien de test indique une preuve partielle dans la suite CPU. « À examiner » indique que cette suite ne suffit pas pour conclure. Les tailles alternatives relèvent de la comparaison de faisabilité L009 et iOS reste hors des quatre plateformes cibles L098. Les thèmes disciplinaires rattachés à L032, L066 ou L077 exigent une qualification spécifique avant extension.

| Programme | Statut déclaré | Chantier | Repère | Test associé ou écart |
|---|---|---|---|---|
| FOUNDATION | implemented | 1. dépôt | L001 | À examiner |
| FOUNDATION | implemented | 2. charte | L001 | À examiner |
| FOUNDATION | implemented | 3. architecture | L001 | À examiner |
| FOUNDATION | implemented | 4. API | L001 | À examiner |
| FOUNDATION | implemented | 5. stockage | L006 | À examiner |
| FOUNDATION | implemented | 6. conteneur | L005 | À examiner |
| FOUNDATION | implemented | 7. identité | L029 | À examiner |
| FOUNDATION | implemented | 8. sécurité | L097 | À examiner |
| FOUNDATION | implemented | 9. CI | L005 | À examiner |
| FOUNDATION | implemented | 10. documentation | L100 | À examiner |
| SAPIENS | prototype | 1. modèles | L007 | À examiner |
| SAPIENS | prototype | 2. raisonnement | L021 | [Partiel](../tests/test_scientific_agent.py) |
| SAPIENS | prototype | 3. contexte | L051 | À examiner |
| SAPIENS | prototype | 4. disciplines | L011 | À examiner |
| SAPIENS | prototype | 5. maths | L031 | À examiner |
| SAPIENS | prototype | 6. logique | L031 | À examiner |
| SAPIENS | prototype | 7. décomposition | L021 | À examiner |
| SAPIENS | prototype | 8. planification | L086 | [Partiel](../tests/test_scientific_orchestration.py) |
| SAPIENS | prototype | 9. routage | L022 | À examiner |
| SAPIENS | prototype | 10. évaluation | L035 | À examiner |
| ALEXANDRIA | prototype | 1. acquisition | L036 | À examiner |
| ALEXANDRIA | prototype | 2. publications | L037 | À examiner |
| ALEXANDRIA | prototype | 3. livres autorisés | L012 | À examiner |
| ALEXANDRIA | prototype | 4. nettoyage | L013 | À examiner |
| ALEXANDRIA | prototype | 5. taxonomie | L011 | À examiner |
| ALEXANDRIA | prototype | 6. vecteurs | L037 | À examiner |
| ALEXANDRIA | prototype | 7. graphe | L037 | À examiner |
| ALEXANDRIA | prototype | 8. recherche | L037 | À examiner |
| ALEXANDRIA | prototype | 9. licences | L012 | À examiner |
| ALEXANDRIA | prototype | 10. actualisation | L040 | À examiner |
| ATHENA | prototype | 1. diagnostic | L026 | À examiner |
| ATHENA | prototype | 2. personnalisation | L029 | À examiner |
| ATHENA | prototype | 3. curriculum | L026 | [Partiel](../tests/test_scientific_athena_learning.py) |
| ATHENA | prototype | 4. méthode socratique | L027 | À examiner |
| ATHENA | prototype | 5. expérimentation | L030 | À examiner |
| ATHENA | prototype | 6. projets | L030 | À examiner |
| ATHENA | prototype | 7. explication | L027 | À examiner |
| ATHENA | prototype | 8. erreurs | L028 | À examiner |
| ATHENA | prototype | 9. difficulté | L026 | À examiner |
| ATHENA | prototype | 10. consolidation | L029 | À examiner |
| MNEMOSYNE | prototype | 1. mémoire courte | L052 | À examiner |
| MNEMOSYNE | prototype | 2. longue | L029 | À examiner |
| MNEMOSYNE | prototype | 3. historique | L056 | À examiner |
| MNEMOSYNE | prototype | 4. compétences | L026 | À examiner |
| MNEMOSYNE | prototype | 5. lacunes | L026 | À examiner |
| MNEMOSYNE | prototype | 6. répétition | L029 | À examiner |
| MNEMOSYNE | prototype | 7. acquis | L030 | À examiner |
| MNEMOSYNE | prototype | 8. suivi | L030 | À examiner |
| MNEMOSYNE | prototype | 9. confidentialité | L056 | À examiner |
| MNEMOSYNE | prototype | 10. synchronisation | L048 | À examiner |
| SOCRATES | prototype | 1. exercices | L028 | À examiner |
| SOCRATES | prototype | 2. examens | L028 | À examiner |
| SOCRATES | prototype | 3. autonomie | L030 | À examiner |
| SOCRATES | prototype | 4. correction | L028 | À examiner |
| SOCRATES | prototype | 5. erreurs | L057 | À examiner |
| SOCRATES | prototype | 6. raisonnement | L021 | À examiner |
| SOCRATES | prototype | 7. pratique | L027 | À examiner |
| SOCRATES | prototype | 8. mesure | L030 | À examiner |
| SOCRATES | prototype | 9. validation | L035 | À examiner |
| SOCRATES | prototype | 10. portfolio | L094 | À examiner |
| HEPHAESTUS | prototype | 1. programmation | L033 | À examiner |
| HEPHAESTUS | prototype | 2. maths | L031 | À examiner |
| HEPHAESTUS | prototype | 3. physique | L032 | À examiner |
| HEPHAESTUS | prototype | 4. chimie | L077 | À examiner |
| HEPHAESTUS | prototype | 5. mécanique | L032 | À examiner |
| HEPHAESTUS | prototype | 6. électronique | L032 | À examiner |
| HEPHAESTUS | prototype | 7. robotique | L077 | À examiner |
| HEPHAESTUS | prototype | 8. ingénierie | L032 | À examiner |
| HEPHAESTUS | prototype | 9. biologie | L066 | À examiner |
| HEPHAESTUS | prototype | 10. isolation | L033 | À examiner |
| PROMETHEUS | prototype | 1. recherche | L066 | [Partiel](../tests/test_scientific_knowledge.py) |
| PROMETHEUS | prototype | 2. publications | L036 | [Partiel](../tests/test_scientific_knowledge.py) |
| PROMETHEUS | prototype | 3. veille | L040 | À examiner |
| PROMETHEUS | prototype | 4. problèmes ouverts | L067 | À examiner |
| PROMETHEUS | prototype | 5. hypothèses | L071 | [Partiel](../tests/test_scientific_research_workflow.py) |
| PROMETHEUS | prototype | 6. interdisciplinarité | L051 | À examiner |
| PROMETHEUS | prototype | 7. expériences | L076 | À examiner |
| PROMETHEUS | prototype | 8. solutions | L072 | À examiner |
| PROMETHEUS | prototype | 9. reproduction | L084 | [Partiel](../tests/test_scientific_research_workflow.py) |
| PROMETHEUS | prototype | 10. rapports | L091 | À examiner |
| NEWTON | prototype | 1. calcul | L031 | [Partiel](../tests/test_scientific_numerics.py) |
| NEWTON | prototype | 2. modélisation | L072 | [Partiel](../tests/test_genesis_symbolic_selection.py) |
| NEWTON | prototype | 3. physique | L032 | [Partiel](../tests/test_scientific_discovery_lab.py) |
| NEWTON | prototype | 4. optimisation | L074 | [Partiel](../tests/test_scientific_expert.py) |
| NEWTON | prototype | 5. relations | L072 | À examiner |
| NEWTON | prototype | 6. méthodes | L076 | À examiner |
| NEWTON | prototype | 7. matériaux | L077 | À examiner |
| NEWTON | prototype | 8. technologies | L069 | À examiner |
| NEWTON | prototype | 9. preuves | L074 | À examiner |
| NEWTON | prototype | 10. reproductibilité | L084 | [Partiel](../tests/test_scientific_research_workflow.py) |
| VERITAS | prototype | 1. sources | L038 | [Partiel](../tests/test_scientific_knowledge.py) |
| VERITAS | prototype | 2. hallucinations | L034 | À examiner |
| VERITAS | prototype | 3. maths | L031 | [Partiel](../tests/test_scientific_numerics.py) |
| VERITAS | prototype | 4. expériences | L081 | [Partiel](../tests/test_scientific_veritas.py) |
| VERITAS | prototype | 5. contradictions | L039 | [Partiel](../tests/test_scientific_veritas.py) |
| VERITAS | prototype | 6. biais | L062 | À examiner |
| VERITAS | prototype | 7. incertitude | L024 | [Partiel](../tests/test_scientific_research_pro.py) |
| VERITAS | prototype | 8. indépendance | L083 | À examiner |
| VERITAS | prototype | 9. experts | L095 | À examiner |
| VERITAS | prototype | 10. registre | L085 | À examiner |
| EVOLUTION | contract_only | 1. collecte | L057 | À examiner |
| EVOLUTION | contract_only | 2. erreurs | L057 | À examiner |
| EVOLUTION | contract_only | 3. pédagogie | L027 | À examiner |
| EVOLUTION | contract_only | 4. datasets | L015 | À examiner |
| EVOLUTION | contract_only | 5. entraînement | L018 | À examiner |
| EVOLUTION | contract_only | 6. spécialisation | L018 | À examiner |
| EVOLUTION | contract_only | 7. rétention | L020 | À examiner |
| EVOLUTION | contract_only | 8. tests | L060 | À examiner |
| EVOLUTION | contract_only | 9. rollback | L060 | À examiner |
| EVOLUTION | contract_only | 10. cycle | L060 | À examiner |
| ARGUS | planned | 1. reconnaissance vocale | L042 | À examiner |
| ARGUS | planned | 2. synthèse | L042 | À examiner |
| ARGUS | planned | 3. vision | L041 | À examiner |
| ARGUS | planned | 4. schémas | L041 | À examiner |
| ARGUS | planned | 5. vidéos | L043 | À examiner |
| ARGUS | planned | 6. documents | L041 | À examiner |
| ARGUS | planned | 7. tableau | L044 | À examiner |
| ARGUS | planned | 8. 3D | L045 | À examiner |
| ARGUS | planned | 9. langues | L042 | À examiner |
| ARGUS | planned | 10. temps réel | L045 | À examiner |
| TITAN | planned | 1. sélection | L009 | À examiner |
| TITAN | planned | 2. pipeline | L017 | À examiner |
| TITAN | planned | 3. 1B | L009 | À examiner |
| TITAN | planned | 4. 3B | L009 | À examiner |
| TITAN | planned | 5. 8B | L009 | À examiner |
| TITAN | planned | 6. 14B | L007 | À examiner |
| TITAN | planned | 7. 32B | L009 | À examiner |
| TITAN | planned | 8. 70B | L009 | À examiner |
| TITAN | planned | 9. experts | L052 | À examiner |
| TITAN | planned | 10. optimisation (tailles à confirmer par benchmarks) | L047 | À examiner |
| AEGIS | planned | 1. web | L097 | À examiner |
| AEGIS | planned | 2. Android | L098 | À examiner |
| AEGIS | planned | 3. iOS | L098 | À examiner |
| AEGIS | planned | 4. Windows | L098 | À examiner |
| AEGIS | planned | 5. Linux/macOS | L098 | À examiner |
| AEGIS | planned | 6. hors ligne | L048 | À examiner |
| AEGIS | planned | 7. distribué | L049 | À examiner |
| AEGIS | planned | 8. ressources | L050 | À examiner |
| AEGIS | planned | 9. sécurité | L097 | À examiner |
| AEGIS | planned | 10. déploiement | L100 | À examiner |
| HUMANITY | planned | 1. université | L093 | À examiner |
| HUMANITY | planned | 2. recherche | L066 | À examiner |
| HUMANITY | planned | 3. communauté | L095 | À examiner |
| HUMANITY | planned | 4. collaboration | L083 | À examiner |
| HUMANITY | planned | 5. bibliothèque | L036 | À examiner |
| HUMANITY | planned | 6. patrimoine | L040 | À examiner |
| HUMANITY | planned | 7. formation | L094 | À examiner |
| HUMANITY | planned | 8. partenariats | L095 | À examiner |
| HUMANITY | planned | 9. autonomie | L030 | À examiner |
| HUMANITY | planned | 10. audit | L099 | À examiner |
