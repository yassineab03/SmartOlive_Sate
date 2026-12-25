# API Gateway

La passerelle Spring Cloud Gateway WebFlux (Java 21) conserve les chemins et le
Bearer original. Elle valide les JWT RS256 via JWKS sans découverte OIDC.

| Destination | Accès |
| --- | --- |
| Gateway | `GET /actuator/health` public |
| Auth-service | Sous `/api/auth`, POST login, refresh et logout et GET `.well-known/jwks.json` publics. GET me exige une identité valide. POST users exige ADMIN. |
| Analysis-service | GET liste/détail et POST calcul sous `/api/parcels/{id}/forecasts` pour ADMIN, AGRONOMIST et FARMER. Analysis recontrôle l’accès actuel à la parcelle via Orchard. |
| Orchard-service | GET liste, détail et observations sous `/api/parcels` pour ADMIN, AGRONOMIST et FARMER. Les imports et affectations du [contrat](../../docs/contracts/README.md) sous `/api/admin` exigent ADMIN. |

Les autres méthodes et chemins sont refusés. Orchard vérifie les affectations
et renvoie le même 404 pour une parcelle absente ou inaccessible.

## Exécution locale et Docker

| Paramètre | JVM sur le poste | Profil Spring `docker` |
| --- | --- | --- |
| `AUTH_SERVICE_URL` | `http://localhost:8081` | `http://auth-service:8080` |
| `ORCHARD_SERVICE_URL` | `http://localhost:8082` | `http://orchard-service:8080` |
| `ANALYSIS_SERVICE_URL` | `http://localhost:8083` | `http://analysis-service:8080` |
| `AUTH_JWKS_URI` | `http://localhost:8081/api/auth/.well-known/jwks.json` | `http://auth-service:8080/api/auth/.well-known/jwks.json` |

`AUTH_ISSUER` doit correspondre exactement au claim `iss` dans les trois services
(par défaut `http://localhost:8081`). L’audience attendue est `olivesmart-api`.
Pour une JVM hors Docker, ne pas charger l’adresse JWKS interne du fichier Compose.

Depuis la racine, utiliser les identifiants locaux du projet choisi et conserver
les mêmes valeurs pour ses volumes. Pour un premier démarrage, suivre le
[guide Docker](../../docs/ENVIRONNEMENT_DOCKER.md). Dans PowerShell, utiliser
la même fenêtre et le même projet Compose pour le [frontend](../../frontend/README.md).

```powershell
docker compose --profile gateway config --quiet
docker compose --profile gateway up -d --build --wait
Invoke-RestMethod http://127.0.0.1:8080/actuator/health
```

Le port publié est configurable via `GATEWAY_PORT`. Pour les tests autonomes,
lancer `mvn test` dans `backend/api-gateway`. Ils utilisent des clés éphémères
et des services HTTP de test.

## Intégration continue

Le workflow [API Gateway CI](../../.github/workflows/api-gateway-ci.yml) complète
la CI du monorepo. Il vérifie les pushes sur `feature/api-gateway` et les PR
vers `dev` ou `main` qui touchent le module hors Markdown, le workflow, Compose,
`.env.example` ou les deux contrats OpenAPI. Une nouvelle exécution annule
l’ancienne sur la même référence Git. Un push et une PR ouverte ont des
références distinctes et peuvent tous deux déclencher le contrôle.

Le job `gateway-checks` utilise Temurin 21 et le Maven du runner Ubuntu 24.04.
Il affiche les versions et met en cache les dépendances à partir du POM.
Pour reproduire la vérification depuis la racine avec Java 21 et Maven 3.9+ :

```powershell
mvn --version
mvn -f backend/api-gateway/pom.xml -B -ntp "-DfailIfNoTests=true" verify
docker compose --env-file .env.example --profile gateway config --quiet
docker buildx build --check backend/api-gateway
```

La compilation, les tests, le packaging ou les contrôles Docker peuvent faire
échouer le job. Un résultat valide exige des tests exécutés et zéro échec ou
erreur. Consulter les XML `backend/api-gateway/target/surefire-reports/TEST-*.xml`
ou télécharger `gateway-surefire` dans le résumé Actions (conservation de
7 jours). Si la compilation échoue avant la création des XML, consulter le
journal Maven. Les deux suites JUnit démarrent la Gateway sur un port libre.
`GatewayApplicationTest` vérifie le démarrage et la santé. `GatewayRoutingTest`
utilise des serveurs HTTP locaux pour Auth, JWKS et Orchard avec la sécurité
réelle de la Gateway. Aucun compte, conteneur métier ou secret n’est nécessaire.

Les contrôles Docker du job vérifient la configuration et le Dockerfile sans
publier d’image. Les valeurs d’exemple servent uniquement à valider Compose.
Pour vérifier aussi la construction multiétape en local sans démarrer de service :

```powershell
docker compose --env-file .env.example -p olive-gateway-phase7 --profile gateway build api-gateway
```

Le workflow [Frontend CI](../../.github/workflows/frontend-ci.yml) s’applique
aux PR vers `dev` et `main` qui modifient le frontend hors documentation ou ce
workflow. Il utilise Node 24 et le verrou npm. Dans `frontend/`, exécuter
`npm ci` sur une installation neuve, puis `npm run typecheck`, `npm run lint`,
`npm run build` et `npm test`. La CI installe Chromium avec Playwright.
Avec Chrome déjà installé, définir `$env:PLAYWRIGHT_CHROME_CHANNEL="chrome"`
avant les tests. Réserver les ports 3100 à 3102 pour la démo bureau/mobile
et la passerelle simulée. La recette avec les services réels reste séparée.

Les deux workflows filtrent les chemins. Avant de rendre leurs jobs obligatoires
sur toutes les PR, prévoir le cas des changements exclus par ces filtres.

## Recette réelle du BFF

Avec les cinq services sains, Chrome et les dépendances frontend installées,
fournir dans un processus de test les variables `RECIPE_EMAIL`, `RECIPE_PASSWORD`
et `RECIPE_ROLE` d’un compte de recette. Depuis la racine, exécuter
`node scripts/check_frontend_gateway.mjs`. Le test ouvre le frontend Docker sur
`127.0.0.1:3000`, vérifie la session, le rôle, la liste et la déconnexion.
L’option `--wait-expiry` attend 16 min 15 s avant quatre lectures concurrentes.
Leur succès confirme la continuité de session. Le nombre de rotations nécessite
une vérification distincte côté Auth-service. Ne jamais enregistrer les
identifiants dans le dépôt.


## Routage des prévisions

La route forecasts précède la route générale `/api/parcels/**` ; son délai de
réponse est de 60 secondes, contre 15 secondes par défaut pour les autres routes.
Le Bearer, le corps JSON (dont requestId) et les paramètres de pagination sont
conservés. Les droits métier, le contrôle des six mois et l'idempotence relèvent
d'Analysis. Le frontend utilise un BFF avec un délai de 65 secondes pour ce parcours.
Le profil gateway seul conserve ses dépendances auth/orchard ; le fichier
`compose.full.yaml` ajoute Analysis à ses dépendances pour la pile complète.
Voir [la recette des prévisions](../../docs/VALIDATION_PREVISIONS.md).
