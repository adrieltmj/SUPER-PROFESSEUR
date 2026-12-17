# Bilan CPU de référence · 17 décembre 2026

Base 72d1a1c et modifications de ce commit. Exécution et vérification technique par Codex sur Linux, Python 3.12.16, pytest 9.2.0. Deux environnements virtuels installés séparément sur le même hôte à partir des modules et tests nécessaires à cette suite. Aucun poids neuronal utilisé.

| Contrôle | Résultat |
|---|---|
| L001 | [150 rattachements](PHASE_01_MATRIX.md) contrôlés contre 15 programmes et 100 repères. 17 rapprochements partiels avec les tests scientifiques, 133 sujets à examiner dans d’autres suites. Contrat lu directement, sans requête HTTP. |
| L002 | 41/41 instruments avec un succès et un rejet de schéma au minimum. 38 locaux et 3 connecteurs simulés. Aucun test ignoré dans les deux bilans finaux. |
| L003 | 1 et 12 étapes acceptées. 0, 13, cycles, référence absente, doublon, correction invalide, nom mal typé, réseau et autorisation absente ou ambiguë refusés avant appel. |
| L004 | Erreur de tolérance négative, deux dépendances bloquées et branche indépendante exécutée. Correction fournie en seconde tentative, changement d’empreinte, altération du journal détectée. Une empreinte seule ne garantit pas l’identité de l’auteur. |
| L005 | [Suite CPU](../.github/workflows/scientific-cpu.yml) intégrée. Deux passages locaux, 126/126 en 6,42 s puis 126/126 en 5,74 s. Comptages identiques. Exécution hébergée Python 3.11 à confirmer. |

Le premier essai a révélé un TypeError sur un nom d’outil de type liste. Le validateur renvoie désormais ValueError avant tout appel. Un premier passage incomplet a ignoré quatre tests. Le contrôle de couverture a détecté les trois instruments sans succès. Après installation complète, pip check ne signale aucune dépendance cassée.

## Reproduction

Créer un environnement Python 3.12 vierge et y exécuter les commandes ci-dessous depuis la racine. Les versions [observées](phase01-python312.txt) concernent Linux Python 3.12. Le workflow Python 3.11 conserve ses contraintes propres.

```sh
python -m pip install -c docs/phase01-python312.txt '.[test,science]'
python -m pip check
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m scientific_cpu_audit -ra tests/test_scientific_orchestration.py tests/test_scientific_numerics.py tests/test_scientific_research_workflow.py tests/test_scientific_agent.py tests/test_scientific_expert.py tests/test_scientific_research_pro.py tests/test_scientific_discovery_lab.py tests/test_genesis_symbolic_selection.py tests/test_scientific_veritas.py tests/test_scientific_knowledge.py tests/test_scientific_athena_learning.py
```

## Comptage par instrument

75 appels réussis et 43 rejets de schéma. Une même épreuve peut appeler plusieurs instruments. Ces nombres mesurent la couverture technique. Ils ne mesurent ni la précision générale ni la disponibilité des services distants. Aucune qualification indépendante du modèle ou des 150 capacités historiques n’en découle.

| Instrument | Appels réussis | Schémas rejetés |
|---|---:|---:|
| newton.identity | 3 | 2 |
| veritas.observations | 18 | 1 |
| cosmos.decay | 3 | 2 |
| genesis.discover | 3 | 1 |
| veritas.reproduce | 2 | 1 |
| prometheus.search | 1 | 1 |
| veritas.compare | 1 | 1 |
| prometheus.plan | 1 | 1 |
| newton.derivative | 1 | 1 |
| newton.linear_solve | 1 | 1 |
| cosmos.oscillator | 1 | 1 |
| veritas.entailment | 2 | 1 |
| newton.regression | 1 | 1 |
| newton.optimize | 1 | 1 |
| cosmos.parallax | 1 | 1 |
| newton.units | 1 | 1 |
| newton.shortest_path | 1 | 1 |
| genesis.predict | 1 | 1 |
| newton.constrained_allocation | 1 | 1 |
| veritas.uncertainty | 1 | 1 |
| newton.bayesian | 1 | 1 |
| newton.precision_sqrt | 1 | 1 |
| genesis.dynamics | 1 | 1 |
| cosmos.ideal_gas | 1 | 1 |
| cosmos.harmonic_energy | 1 | 1 |
| cosmos.diffusion | 1 | 1 |
| genesis.select_models | 3 | 1 |
| veritas.dimensions | 2 | 1 |
| veritas.conservation | 2 | 1 |
| veritas.measurement | 2 | 1 |
| veritas.contradictions | 2 | 1 |
| veritas.replication | 2 | 1 |
| prometheus.openalex | 1 | 1 |
| prometheus.arxiv | 1 | 1 |
| prometheus.map | 1 | 1 |
| athena.stage | 1 | 1 |
| athena.classify | 2 | 1 |
| athena.deduplicate | 1 | 1 |
| athena.evidence | 1 | 1 |
| athena.path | 1 | 1 |
| athena.consolidate | 2 | 1 |
