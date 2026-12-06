# Services métier

Chaque dossier contiendra un service autonome, son build, ses tests et son Dockerfile.

| Service | Responsabilité | Stack prévue |
|---|---|---|
| api-gateway | Routage et validation des jetons | Java 21, Spring Cloud Gateway |
| orchard-service | Exploitations, parcelles, droits et observations | Java 21, Spring Boot, PostgreSQL/PostGIS |
| analysis-service | Demandes, prévisions et signalements | Java 21, Spring Boot, PostgreSQL |

Les services restent à implémenter. Chaque service métier possède ses données
et ses identifiants ; aucun ne lit directement les tables privées d'un autre.
Les services métier vérifient aussi les autorisations sur les parcelles.
