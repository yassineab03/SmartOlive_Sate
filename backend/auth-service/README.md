# Auth service

Service implémenté avec **Java 21, Spring Boot 4.0.10, Spring Security et PostgreSQL**.
Flyway crée et fait évoluer son schéma. Le build Docker exécute les tests Maven.

Rôles métier : administrateur, agronome et exploitant. Les droits sur une parcelle
sont contrôlés par les services métier à partir de l'identifiant utilisateur.
Il n'y a pas d'inscription publique : seul un administrateur peut créer un compte.

La gateway et les services métier vérifieront les JWT avec Spring Security ;
ils ne consulteront pas directement les tables de comptes.

## Démarrage depuis la racine du dépôt

```powershell
.\scripts\setup-auth.ps1
docker compose --profile auth up -d --build --wait
docker compose --profile auth ps
```

`setup-auth.ps1` ajoute les paramètres manquants au `.env` existant sans changer
les mots de passe des bases. Sur un clone neuf, il appelle `setup-env.ps1`.
Sur Linux/macOS, compléter manuellement les paramètres AUTH de `.env.example`.
Le premier build télécharge Java/Maven dans Docker ; Java n'est pas requis sur le PC.

API locale : `http://localhost:8081`. Healthcheck : `/actuator/health`.
Le profil local crée une seule fois le compte administrateur indiqué par
`AUTH_BOOTSTRAP_ADMIN_EMAIL` et `AUTH_BOOTSTRAP_ADMIN_PASSWORD` dans `.env`.
Un redémarrage ne remplace ni ses identifiants ni ses rôles. Modifier `.env`
ne réinitialise pas un compte existant.

## API et comportement

| Méthode | Route | Accès |
|---|---|---|
| POST | /api/auth/login | Email et mot de passe |
| POST | /api/auth/refresh | Jeton de renouvellement |
| POST | /api/auth/logout | Jeton de renouvellement ; réponse 204 idempotente |
| GET | /api/auth/me | JWT Bearer valide et compte actif |
| POST | /api/auth/users | Administrateur actif |
| GET | /api/auth/users?page=0&size=20&q=&role=FARMER | Liste et recherche, administrateur actif uniquement |
| GET | /api/auth/users/{id} | Résumé d’un compte, administrateur actif uniquement |
| GET | /api/auth/.well-known/jwks.json | Clé publique RSA |

Contrat complet : [openapi.yaml](openapi.yaml). Il s'agit d'un fichier de contrat,
pas d'une interface Swagger déployée. Le serveur refuse les champs JSON inconnus.
Erreurs : 400 entrée invalide, 401 authentification invalide, 403 interdit,
409 email déjà présent, 429 trop de tentatives de connexion.

Connexion : `{"email":"admin@olivesmart.local","password":"votre-mot-de-passe-local"}`.
La réponse contient `accessToken`, `tokenType`, `expiresIn`, `refreshToken`,
`refreshExpiresAt`. Envoyer `Authorization: Bearer <accessToken>` aux routes protégées.
Pour refresh/logout : `{"refreshToken":"<jeton-reçu>"}`.
Pour créer un compte : email, displayName, password (12 à 128 caractères),
role parmi ADMIN, AGRONOMIST et FARMER.

Les listes renvoient `items`, `page`, `size`, `totalElements` et `totalPages`.
Chaque résumé contient uniquement `id`, `email`, `displayName`, `role` et `enabled`.
La recherche `q` (100 caractères maximum) porte sur le nom et l’email, sans casse ;
les caractères `%` et `_` sont traités littéralement. La pagination va de 1 à 100
éléments, avec un ordre stable par email/id. Le service revérifie le rôle et
l’état actuels de l’administrateur en base, même si son JWT reste valide.

JWT RSA : 15 minutes, émetteur configurable, audience `olivesmart-api`, UUID
utilisateur dans `sub`, rôles dans `roles`. Les futurs services doivent valider
signature, expiration, émetteur et audience et convertir les rôles avec `ROLE_`.
Utiliser explicitement l'URL JWKS interne
`http://auth-service:8080/api/auth/.well-known/jwks.json` : ce service ne publie
pas de découverte OAuth2/OIDC.

Les jetons de renouvellement ont une échéance absolue de sept jours par session.
Ils sont stockés uniquement sous forme SHA-256, tournent à chaque utilisation,
et leur rejeu révoque toute la famille de cette session. Les requêtes de
renouvellement doivent être sérialisées côté client : deux appels simultanés
avec le même jeton déclenchent volontairement la détection de rejeu.
La déconnexion empêche le renouvellement ; les JWT d'accès déjà émis gardent
leur validité jusqu'à leur expiration. Les sessions de connexions distinctes
sont indépendantes. Les comptes désactivés ne peuvent plus se connecter,
renouveler ou consulter `/me`.

## Clés et limites du périmètre

Le profil local génère une clé RSA de 3072 bits dans le volume `olivesmart_auth_keys`.
La clé privée n'est ni publiée par JWKS ni copiée dans Git ou l'image. Le volume
conserve la clé au redémarrage. Hors profil local, provisionner une clé RSA privée
DER PKCS#8 `signing-private.key` dans `AUTH_KEY_DIRECTORY`, avec droits restreints.
Une clé manquante fait échouer le démarrage ; aucune nouvelle clé n'est générée
silencieusement hors du mode local. La rotation avec chevauchement de plusieurs
clés publiques n'est pas encore implémentée.

Les mots de passe utilisent PBKDF2 via Spring Security. Les tentatives de connexion
sont limitées en mémoire à 10 par compte et 60 par adresse en une minute ; cette
limite convient à une instance locale. Une configuration distribuée et la gestion
des proxys de confiance devront précéder un déploiement multi-instance.

L'API accepte des Bearer tokens, sans authentification par cookie ou HTTP Basic.
L'intégration Next.js devra définir sa session BFF et les protections associées.
La récupération des mots de passe, MFA, les écrans de gestion et les autorisations
sur les parcelles restent hors de cette première implémentation.

## Tests

```powershell
.\.venv\Scripts\python.exe scripts/check_auth_api.py
```

Ce contrôle appelle l'API réelle contre PostgreSQL, teste les rôles, la rotation,
le rejeu concurrent et recrée le conteneur pour vérifier clés et sessions. Il crée
puis supprime ses comptes de test. L'administrateur local est conservé.

Avec Java 21 et Maven installés, les tests du service seul sont aussi exécutables :

```powershell
mvn -f backend/auth-service/pom.xml verify
```

Ces tests utilisent H2 en mode PostgreSQL, sans toucher la base Docker.
Le job GitHub `auth-checks` exécute les tests Maven via le build Docker puis les
tests HTTP sur PostgreSQL. Voir aussi `docs/AUTHENTIFICATION.md` à la racine.
