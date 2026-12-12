# Sécurité

Prototype local, non destiné à une exposition publique. Ne pas saisir de données sensibles. Ne jamais publier de clés, mots de passe ou bases SQLite. Signaler les vulnérabilités en privé au mainteneur, sans publier de secrets dans les issues.

Contrôles actuels : scrypt salé, jetons opaques hachés et expirants, révocation, requêtes SQL paramétrées, séparation des utilisateurs, limitation locale des tentatives, conteneur non-root, permissions CI en lecture. Limites : pas de MFA, TLS, rotation de secrets centralisée, protection distribuée, audit externe ou sauvegarde automatisée. Les tests de sécurité actuels sont ciblés et non exhaustifs.
