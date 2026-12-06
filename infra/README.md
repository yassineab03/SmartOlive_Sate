# Infrastructure commune

Emplacement réservé aux configurations Docker, PostgreSQL et Keycloak.
Le fichier `compose.yaml` à la racine reste à créer avec les Dockerfiles des services.
Aucun conteneur n'est lancé par la réorganisation du dépôt.

Ordre de préparation :

1. PostgreSQL/PostGIS et bases ou schémas propres aux services.
2. Keycloak, rôles et comptes locaux.
3. Dockerfiles des applications, puis Compose, volumes et healthchecks.
4. RabbitMQ et worker si un traitement long réel justifie l'asynchrone.

`.env.example` donne les noms proposés ; les vrais secrets restent dans `.env`.
