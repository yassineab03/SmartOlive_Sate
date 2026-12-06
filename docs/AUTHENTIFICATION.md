# Authentification OliveSmart

## Choix retenu

Le 6 décembre 2026, l'équipe a retenu Spring Boot et Spring Security avec un
service d'authentification dédié. L'implémentation se trouve dans
`backend/auth-service/`, avec migrations Flyway, tests et profil Docker `auth`.
La gateway et l'intégration frontend restent à développer.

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

## Contrat implémenté

| Méthode | Route via la gateway | Résultat attendu |
|---|---|---|
| POST | /api/auth/login | Authentifier le compte et ouvrir une session |
| POST | /api/auth/refresh | Renouveler la session avec un jeton de renouvellement valide |
| POST | /api/auth/logout | Révoquer la session de renouvellement |
| GET | /api/auth/me | Retourner l'identité et les rôles de l'utilisateur authentifié |
| POST | /api/auth/users | Créer un compte, réservé à un administrateur actif |
| GET | /api/auth/.well-known/jwks.json | Distribuer la clé publique de validation |

La création des comptes est réservée à l'administrateur ; il n'y a pas
d'inscription publique. Les écrans de gestion, la route de désactivation et la
récupération des mots de passe restent à développer. L'état désactivé est déjà
respecté à la connexion, au renouvellement et dans `/me`.
Le contrat OpenAPI est dans `backend/auth-service/openapi.yaml`.

Les mots de passe sont hachés avec le PasswordEncoder PBKDF2 de Spring Security.
Les JWT d'accès durent 15 minutes et ont une signature asymétrique RSA : clé
privée dans auth-service, clés publiques pour la vérification. Spring Security
Resource Server assurera la validation des jetons dans les services Spring,
avec contrôle de la signature, de l'expiration, de l'émetteur et de l'audience.
JWKS distribue la clé publique. La clé privée est persistée dans un volume local,
générée automatiquement seulement dans le mode local. La rotation avec
chevauchement de plusieurs clés publiques reste à implémenter.

Les jetons de renouvellement sont opaques, rotatifs et stockés sous forme
d'empreinte SHA-256 en base. Chaque session a une échéance absolue de sept jours.
Le rejeu d'un ancien jeton révoque sa famille ; les appels concurrents sont
sérialisés par verrouillage PostgreSQL. Le client doit éviter les renouvellements
concurrents. La déconnexion révoque le renouvellement ; un JWT d'accès
déjà émis reste valable jusqu'à son expiration, sauf mécanisme de révocation
supplémentaire. Deux connexions distinctes créent des familles indépendantes.

La stratégie de session Next.js reste à choisir avant l'implémentation : BFF ou
cookies sécurisés, protections CSRF adaptées, règles CORS et HTTPS hors du poste
local. Aucun stockage de jeton dans le navigateur n'est imposé par cette structure.
La connexion est limitée en mémoire par compte et adresse (10 et 60 tentatives
par minute). Cette limitation est locale à l'instance et ignore les en-têtes de
proxy non fiables ; elle devra évoluer avec le déploiement. Les mots de passe et
jetons ne sont pas journalisés par l'application.

Cette API d'authentification applicative n'est pas présentée comme un serveur
OAuth2/OIDC complet. Si ces protocoles deviennent nécessaires, utiliser une
implémentation dédiée plutôt que reconstruire le protocole dans les contrôleurs.

## Infrastructure et vérification

auth-service possède une base PostgreSQL dédiée, avec son propre utilisateur.
Les autres services n'accèdent pas à ses tables. Les clés privées et vrais secrets
restent hors de Git et ne sont pas remplacés par les valeurs d'exemple du dépôt.

Les tests couvrent connexion acceptée et refusée, JWT expirés ou invalides,
émetteur/audience, absence d'élévation de rôle, rotation/révocation et rejeu
concurrent. Les tests HTTP PostgreSQL vérifient aussi la persistance des clés,
des comptes et des sessions après recréation du conteneur. L'autorisation sur
une parcelle sera testée avec orchard-service lors de son implémentation.

Démarrage : `scripts/setup-auth.ps1`, puis
`docker compose --profile auth up -d --build --wait`.
Consulter `backend/auth-service/README.md` pour les identifiants locaux et le détail.

Référence de configuration : [Spring Security — validation des JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html).
