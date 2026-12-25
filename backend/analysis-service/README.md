# Analysis service

Java 21 / Spring Boot 4.0.10 / Spring Security / JDBC / Flyway.
Le service récupère une fenêtre autorisée via Orchard, appelle FastAPI et conserve
une prévision immuable dans sa base `analysis`. Aucun accès direct aux tables
Orchard/Auth, aucun modèle chargé ni entraînement dans le service Java.

## Contrat v1

Voir `openapi.yaml` et `examples/` (exemples fictifs de structure, distincts de la
recette réelle). Les réponses d'erreur suivent `{code, message}`.

| Méthode et chemin | Comportement |
|---|---|
| GET /actuator/health | Santé de l'application et de sa base ; public |
| POST /api/parcels/{parcelId}/forecasts | Calcul demandé, ou replay d'une demande enregistrée ; HTTP 200 |
| GET /api/parcels/{parcelId}/forecasts?page=0&size=20 | Consultation paginée des prévisions de cette parcelle |
| GET /api/parcels/{parcelId}/forecasts/{forecastId} | Détail, avec entrée exacte et provenance |

Body POST : `{"requestId":"<UUID unique>","targetMonth":"2025-02"}`.
Le service déduit août 2024 à janvier 2025 ; l'utilisateur ne fournit ni
observations, ni identité de demandeur, ni version de modèle.

Le mois cible doit être compris entre 2001-01 et le mois UTC courant inclus.
Les six mois précédents doivent être terminés. Le service lit une ou deux années
Orchard, sélectionne les mois exacts, refuse doublons et mesures rejetées/manquantes.
NDVI doit être dans [-1,1], rouge/NIR non négatifs ; toutes les valeurs sont finies.
Une acquisition doit être datée dans le mois annoncé. Aucune interpolation.
FastAPI calcule lui-même les caractéristiques saisonnières et sa normalisation.

La réponse FastAPI doit correspondre au mois demandé, fournir un NDVI fini,
un horizon de 1 mois, les versions et une liste d'avertissements textuels.
Pas de clipping silencieux ni d'intervalle de confiance inventé.

## Droits et frontières

ADMIN, FARMER et AGRONOMIST sont autorisés à appeler les routes, sous réserve de
l'accès réel à la parcelle. JWT validé par JWKS : signature, issuer, audience,
expiration présente et valide, sujet UUID canonique. Le JWT est transmis uniquement
à Orchard et n'est ni envoyé à FastAPI ni stocké en base.

Chaque POST/GET appelle Orchard pour vérifier l'accès actuel avant toute consultation
des prévisions ; le rôle seul ne suffit pas. Tous les utilisateurs ayant actuellement
accès à la même parcelle peuvent consulter son historique de prévisions, quel que
soit le demandeur initial. Les autres utilisateurs reçoivent 404, y compris sur
les listes/compteurs et retries. Un détail appartenant à une autre parcelle donne 404.
Une révocation prend effet à la requête suivante. Un second contrôle a lieu après
l'inférence et avant l'écriture, sans prétendre réaliser une transaction distribuée
atomique avec les affectations Orchard.

## Idempotence et historique

`requestId` est obligatoire et sa portée est l'utilisateur authentifié.
La contrainte UNIQUE(requested_by,request_id) garantit un seul résultat enregistré.
Même clé + même parcelle/mois : résultat existant renvoyé sans recalcul si déjà stocké.
Même clé + autre parcelle/mois : HTTP 409, sans écrasement.
Une nouvelle clé crée une nouvelle entrée historique, même pour le même mois.

Des appels simultanés peuvent lancer plusieurs inférences avant la première écriture,
mais PostgreSQL n'enregistre qu'une ligne et toutes les réponses reprennent le même
résultat stocké. Ce mécanisme garantit l'idempotence de l'écriture, pas un appel
réseau exactement une fois. Une panne avant enregistrement peut conduire au recalcul
lors d'une relance. Aucune ligne « réussie » n'est stockée en cas d'échec d'inférence.

Les appels HTTP s'effectuent sans transaction de base maintenue ouverte. L'écriture
est un INSERT atomique, suivi de la lecture de la ligne gagnante. Les GET n'appellent
jamais FastAPI. Pagination de 1 à 100, page de 0 à 1 000 000, ordre createdAt/id
décroissant ; les compteurs concernent uniquement la parcelle contrôlée.

## Stockage

Migration `V1__forecasts.sql` : identité, demandeur, requestId, date UTC, parcelle,
mois cible, prédiction, versions, six observations réellement transmises, provenance
disponible et avertissements. UUID de compte/parcelle conservés comme références,
sans FK ni jointure inter-bases. Aucune propriété d'exploitation n'est inventée.
Seuls les résultats d'inférence compatibles sont enregistrés.

## Démarrage

Les artefacts FastAPI doivent déjà être préparés suivant `ai/inference-service/README.md`.
Depuis la racine du dépôt :

```powershell
docker compose --profile analysis config --quiet
docker compose --profile analysis up -d --build --wait analysis-service
Invoke-RestMethod http://127.0.0.1:8083/actuator/health
```

Ce profil démarre ses dépendances PostgreSQL, Auth, Orchard et FastAPI, sans changer
le routage gateway ni les écrans frontend. Port local lié à 127.0.0.1 uniquement.
Le modèle n'est pas exposé par la gateway dans cette tâche.

Variables : ANALYSIS_DB_URL, ANALYSIS_DB_USER, ANALYSIS_DB_PASSWORD, AUTH_ISSUER,
AUTH_JWKS_URI, ORCHARD_SERVICE_URL, INFERENCE_SERVICE_URL,
UPSTREAM_CONNECT_TIMEOUT_MS (3000), UPSTREAM_RESPONSE_TIMEOUT_MS (15000).
ANALYSIS_PORT configure le port publié (8083). JVM hors Docker : fournir les mêmes
variables avec les URL locales et lancer `mvn spring-boot:run` dans ce module.

Exemple PowerShell après connexion à Auth (ne pas enregistrer le jeton) :

```powershell
$headers = @{ Authorization = "Bearer $accessToken" }
$body = @{ requestId = [guid]::NewGuid().ToString(); targetMonth = '2025-02' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8083/api/parcels/$parcelId/forecasts" -Headers $headers -ContentType application/json -Body $body
```

## Erreurs

- 400 : format ou pagination invalide, cible future.
- 401 : identité absente/invalide ou expirée pendant l'appel Orchard.
- 403 : rôle refusé.
- 404 : parcelle/prévision absente ou inaccessible.
- 409 : clé d'idempotence réutilisée avec un autre périmètre.
- 422 : fenêtre d'observations insuffisante ou incohérente.
- 502 : réponse d'un service amont incompatible.
- 503 : amont/base indisponible ou timeout, sans prédiction de secours.

Pas de retry automatique des calculs ni de file de jobs. Un client peut rejouer
son requestId en cas de réponse perdue. La santé locale ne garantit pas qu'un
amont reste disponible : ces pannes sont traitées explicitement à la requête.

## Tests et recette

```powershell
mvn -f backend/analysis-service/pom.xml -B -ntp verify
.\.venv\Scripts\python.exe backend/analysis-service/tools/check_contract.py
.\.venv\Scripts\python.exe backend/analysis-service/tools/check_analysis_api.py
```

Tests autonomes : contrôleurs/rôles, JWT réels de test, services HTTP simulés,
chronologie, erreurs, timeout et idempotence ; repository simulé dans ces tests.
La recette séparée utilise PostgreSQL/Auth/Orchard/FastAPI réels, des mesures
existantes et trois comptes temporaires. Elle contrôle quatre requêtes concurrentes,
une seule ligne en base, les droits, l'accord avec FastAPI et la survie d'une
prévision à un redémarrage d'analysis-service. Elle nettoie uniquement ses comptes,
affectations et prévisions ; les observations scientifiques sont inchangées.

CI : compilation et tests autonomes sans données scientifiques ; la recette réelle
reste locale et nécessite les données/artefacts ignorés par Git. Les preuves sont
conservées dans `.runtime/analysis-build.log` et `.runtime/analysis-recipe.json`.

## Suite

Ajouter les routes forecasts à la gateway, puis les écrans de calcul/consultation
dans Next.js et une recette depuis l'interface. Le NDVI prévu est un indicateur
de végétation, pas un diagnostic validé de stress hydrique ni une prévision sur plusieurs années.
