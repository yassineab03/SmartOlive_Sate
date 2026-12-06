# Infrastructure commune

Emplacement réservé aux configurations Docker et PostgreSQL/PostGIS.
Le fichier `compose.yaml` à la racine reste à créer avec les Dockerfiles des services.
Aucun conteneur n'est lancé par la réorganisation du dépôt.

Ordre de préparation :

1. PostgreSQL/PostGIS et bases ou schémas propres aux services.
2. Base propre à auth-service, clés de signature locales et comptes de développement.
3. Dockerfiles des applications, puis Compose, volumes et healthchecks.
4. RabbitMQ et worker si un traitement long réel justifie l'asynchrone.

`.env.example` donne les noms proposés ; les vrais secrets restent dans `.env`.
Les clés privées de signature seront montées comme secrets, hors de Git. La
base d'authentification aura ses propres identifiants, comme les autres services.
