# Services métier

Chaque dossier contiendra un service autonome, son build, ses tests et son Dockerfile.

| Service | Responsabilité | Stack prévue |
|---|---|---|
| api-gateway | Routage et validation des jetons | Java 21, Spring Cloud Gateway |
| auth-service | Comptes, mots de passe, rôles et jetons | Java 21, Spring Boot, Spring Security, PostgreSQL |
| orchard-service | Exploitations, parcelles, droits et observations | Java 21, Spring Boot, PostgreSQL/PostGIS |
| analysis-service | Demandes, prévisions et signalements | Java 21, Spring Boot, PostgreSQL |

auth-service et orchard-service sont implémentés, avec les profils Docker `auth`
et `orchard`. La gateway et analysis-service restent à développer. Chaque service possède ses données
et ses identifiants ; aucun ne lit directement les tables privées d'un autre.
Les services métier vérifient aussi les autorisations sur les parcelles.
La gateway et les services Spring valideront les JWT avec Spring Security.
L'auth-service possède sa propre base ; les autres services ne lisent pas ses tables.
