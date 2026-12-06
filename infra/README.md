# Infrastructure commune

`compose.yaml` à la racine démarre PostgreSQL 16 / PostGIS 3.5 avec un volume
persistant, un healthcheck et trois bases isolées. Les scripts dans `postgres/`
créent les comptes et bases au premier démarrage et testent leurs accès.
Voir [le guide Docker](../docs/ENVIRONNEMENT_DOCKER.md).

Ordre de préparation :

1. Lancer et vérifier PostgreSQL/PostGIS avec le guide commun.
2. Tester auth-service via le profil `auth`, puis implémenter gateway et applications.
3. Ajouter leurs Dockerfiles, connexions et healthchecks à Compose.
4. RabbitMQ et worker si un traitement long réel justifie l'asynchrone.

`.env.example` donne les noms proposés ; les vrais secrets restent dans `.env`.
Les clés privées de signature seront montées comme secrets, hors de Git. La
base d'authentification possède déjà ses propres identifiants, comme les autres services.
