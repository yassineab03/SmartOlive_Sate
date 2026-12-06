# Authentification OliveSmart

## Choix retenu

Le 6 décembre 2026, l'équipe a retenu Spring Boot et Spring Security avec un
service d'authentification dédié. Ce document décrit la conception ; aucun
serveur d'authentification n'est encore implémenté.

```text
Next.js → API Gateway → auth-service → base des comptes
                     → orchard-service → base des parcelles
                     → analysis-service → base des analyses
                                        → FastAPI
```

La connexion passe par la gateway vers auth-service. Les requêtes métier portent
ensuite une identité vérifiable. Les appels entre services et vers FastAPI
devront également avoir un mécanisme d'authentification explicite ; un service
interne n'est pas considéré comme authentifié uniquement parce qu'il est sur Docker.

## Responsabilités

| Composant | Responsabilité |
|---|---|
| auth-service | Comptes, hachage des mots de passe, rôles, connexion, émission des JWT et sessions de renouvellement |
| API Gateway | Routage, validation des JWT et règles d'accès aux routes |
| Services métier | Validation des JWT et autorisation sur les ressources demandées |
| Next.js | Interface de connexion et gestion de session conforme au contrat retenu |

Les rôles sont administrateur, agronome et exploitant. Un rôle ne donne pas à
lui seul accès à toutes les parcelles : orchard-service vérifie la relation
entre l'utilisateur et l'exploitation ou la parcelle. L'identifiant utilisateur
provient du jeton validé, pas d'un champ libre envoyé par le navigateur.

## Contrat proposé, à préciser avant implémentation

| Méthode | Route via la gateway | Résultat attendu |
|---|---|---|
| POST | /api/auth/login | Authentifier le compte et ouvrir une session |
| POST | /api/auth/refresh | Renouveler la session avec un jeton de renouvellement valide |
| POST | /api/auth/logout | Révoquer la session de renouvellement |
| GET | /api/auth/me | Retourner l'identité et les rôles de l'utilisateur authentifié |

La création des comptes, leur désactivation et la récupération des mots de passe
devront aussi être définies. Aucun client ne peut s'attribuer un rôle privilégié.

Les mots de passe seront hachés avec un PasswordEncoder adaptatif. Les JWT
d'accès auront une courte durée de vie et une signature asymétrique : clé
privée dans auth-service, clés publiques pour la vérification. Spring Security
Resource Server assurera la validation des jetons dans les services Spring,
avec contrôle de la signature, de l'expiration, de l'émetteur et de l'audience.
La rotation des clés et la distribution des clés publiques doivent être prévues.

Les jetons de renouvellement seront opaques, rotatifs et stockés sous forme
d'empreinte en base. La déconnexion révoque le renouvellement ; un JWT d'accès
déjà émis reste valable jusqu'à son expiration, sauf mécanisme de révocation
supplémentaire. La gestion des sessions simultanées devra être explicitée.

La stratégie de session Next.js reste à choisir avant l'implémentation : BFF ou
cookies sécurisés, protections CSRF adaptées, règles CORS et HTTPS hors du poste
local. Aucun stockage de jeton dans le navigateur n'est imposé par cette structure.
Limiter les tentatives de connexion et ne jamais journaliser mots de passe ou jetons.

Cette API d'authentification applicative n'est pas présentée comme un serveur
OAuth2/OIDC complet. Si ces protocoles deviennent nécessaires, utiliser une
implémentation dédiée plutôt que reconstruire le protocole dans les contrôleurs.

## Infrastructure et vérification

auth-service possède une base PostgreSQL dédiée, avec son propre utilisateur.
Les autres services n'accèdent pas à ses tables. Les clés privées et vrais secrets
restent hors de Git et ne sont pas remplacés par les valeurs d'exemple du dépôt.

Les tests d'implémentation devront couvrir : connexion acceptée et refusée,
jetons expirés ou invalides, renouvellement et révocation, accès interdit à une
parcelle d'un autre utilisateur et absence d'élévation de rôle.

Référence de configuration : [Spring Security — validation des JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html).
