# Architecture FOUNDATION 0.2

Le monolithe modulaire est volontaire : les interfaces sont stables mais les microservices et Kubernetes attendront des besoins mesurés. API FastAPI / service Auth / Store SQLite / pédagogie déterministe / contrats de moteur et de fournisseur. L'application dispose d'une factory et d'un cycle de vie initialisant les migrations. L'API publique de démonstration reste compatible avec 0.1, les données persistantes sont privées.

## Architecture cible
SAPIENS : fournisseur de modèles interchangeable et raisonnement. ALEXANDRIA : acquisition sourcée, droits, index et provenance. ATHENA : parcours et explication. MNEMOSYNE : acquis et révision. SOCRATES : examens sans assistance et transfert. HEPHAESTUS : exécution isolée, quotas, aucun réseau par défaut. PROMETHEUS : recherche bornée et journalisée. NEWTON : expériences reproductibles. VERITAS : provenance et vérification indépendante. EVOLUTION : données versionnées, évaluation, approbation et rollback. ARGUS : voix, vision. TITAN : modèles et entraînement. AEGIS : déploiement. HUMANITY : accessibilité et résultats humains.

## Invariants
Ne jamais enseigner une hypothèse comme un fait. Le contrat Evidence est un contrôle de métadonnées, pas une preuve scientifique. ReleaseGate est une règle pure, pas un pipeline d'entraînement. Aucun moteur planifié ne doit simuler un résultat réussi. Aucun secret, corpus privé ou donnée personnelle dans Git. Ne pas exécuter du code produit par un LLM dans le processus API. Les évaluations doivent mesurer le transfert, la rétention et l'autonomie sans IA.

## Limites
SQLite local, pas de récupération de compte, de TLS, de MFA, de protection distribuée, de sauvegarde automatisée ni d'audit externe. Les identifiants de démonstration ne doivent pas être des données personnelles. Les limites par IP ne suffisent pas à une exposition publique. La taille des requêtes doit également être imposée par un proxy de confiance. Les exercices ont des solutions publiques. Les tests ne constituent pas une certification.
