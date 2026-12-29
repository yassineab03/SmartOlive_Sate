# Orchard service

Service Java 21 / Spring Boot 4.0.10 / Spring Security / JDBC / Flyway.
Il possède les parcelles PostGIS, observations mensuelles, sources d'import et
affectations d'accès. Il ne lit ni la base des comptes ni celle des prévisions.

## Contrat de l'équipe

Contrat v1 : [docs/contracts/README.md](../../docs/contracts/README.md).
OpenAPI : [orchard.openapi.yaml](../../docs/contracts/orchard.openapi.yaml).
Exemples JSON pour Soufiane : `docs/contracts/examples/` (fictifs, identifiés comme tels).
Amine doit préserver les préfixes `/api/parcels/**` et `/api/admin/**` à la gateway.

## Démarrer depuis la racine du dépôt

```powershell
.\scripts\setup-auth.ps1
docker compose --profile orchard up -d --build --wait
docker compose --profile orchard ps
```

Le profil orchard démarre PostgreSQL, auth-service et orchard-service. Port local
orchard : `http://localhost:8082`, configurable par `ORCHARD_PORT` dans `.env`.
Java/Maven sont dans le build Docker ; ils ne sont pas requis sur le PC.
Les migrations utilisent le compte orchard_app ; PostGIS est provisionné par
l'initialisation administrateur de l'infrastructure. Ne pas supprimer les volumes.

## Import réel, depuis le poste possédant les fichiers

```powershell
.\.venv\Scripts\python.exe scripts/import_orchard_data.py
.\.venv\Scripts\python.exe scripts/verify_orchard_data.py
```

Ces scripts utilisent uniquement la bibliothèque standard Python. `python` peut
remplacer le chemin du venv si Python est installé. Le client d'import se connecte
avec l'administrateur local configuré dans `.env` sans afficher ses identifiants.

Sources lues, sans modification :

- `ai/research/data/processed/sentinel_history_2021_2025/parcels.geojson`.
- `ai/research/data/processed/sentinel_enriched_2020_2025/monthly_history.csv`.
- `status.json` du dossier enrichi, contrôlé avant envoi.

Résultat vérifié sur le poste de Yassine : **563 polygones et 40 536 lignes
calendaires**, dont **40 280 mesures valides et 256 mois sans mesure**, sur
2020–2025. Les 561 parcelles ayant des mesures exploitables ne doivent pas être
confondues avec les 563 polygones du calendrier complet.

Les lots sont atomiques (250 lignes par défaut, maximum 500), traçables par SHA-256,
et rejouables sans duplication. Un changement de source ou de contenu renvoie
409, sans écrasement. Les imports incomplets restent invisibles aux lecteurs.
Relancer la même commande reprend les lots manquants et finalise les sources
dont le compte correspond à `expectedRows`. Une nouvelle version scientifique
avec des valeurs différentes nécessite une stratégie de migration explicite ;
changer simplement la clé ne remplace pas les anciennes observations.

Les SHA déclarés sont calculés par le client de confiance ; le serveur reçoit
des lots JSON, pas le fichier d'origine. Le vérificateur local compare en plus
toutes les valeurs numériques et métadonnées, ainsi que les géométries, aux
sources. Son compte rendu est dans `.runtime/orchard-data-verification.json`.

Les mois sans mesure gardent des valeurs nulles. Ni interpolation ni diagnostic
de stress hydrique. La classification olivier est issue du relevé terrain daté ;
elle ne prouve pas la stabilité de la culture durant toute la période historique.
Les métadonnées scientifiques originales sont conservées dans la base.

Un clone ne contient pas tous ces fichiers volumineux. Les partager suivant
`docs/DEMARRAGE_EQUIPE.md`. L'application et ses tests CI démarrent sans eux.

## Affectations et accès

L’interface ADMIN utilise `GET /api/admin/parcels?page=0&size=20&q=` pour rechercher
des résumés de parcelles finalisées par nom, identifiant source ou région.
`assignedTo=<UUID>` limite cette liste aux accès explicitement attribués à un
utilisateur. La réponse paginée contient seulement id, sourceId, name et region :
elle évite de charger les géométries pour gérer les affectations. Cette route est
réservée à ADMIN dans Orchard et la Gateway. Le BFF vérifie le compte cible via
Auth avant une affectation ; aucun accès direct entre bases n’est ajouté.

- ADMIN consulte toutes les parcelles finalisées et gère imports/affectations.
- FARMER et AGRONOMIST n'ont accès qu'aux parcelles explicitement affectées.
- Aucun propriétaire ou compte n'est inventé pendant l'import.
- Une zone n'est pas une exploitation : `farmId` reste null pour ces sources.
  La table des exploitations est préparée, mais son CRUD reste hors de ce parcours.
- Les affectations utilisent un UUID de compte fourni par auth-service, sans
  requête à sa base privée. L'administrateur vérifie le compte avant affectation.
- Inexistant et non autorisé donnent tous deux 404 ; les compteurs et années
  sont aussi filtrés. Retirer une affectation prend effet à la requête suivante.
- Les rôles dans un JWT gardent leur durée de validité ; le service n'interroge
  pas auth-service à chaque appel pour vérifier une désactivation globale.

Pour accorder un accès avec un JWT administrateur :

```text
PUT /api/admin/parcels/{parcelId}/access/{userId}
Authorization: Bearer <accessToken>
```

Réponse 204. Retrait : même URL en DELETE. Liste des affectations :
`GET /api/admin/parcels/{parcelId}/access`. Les changements sont audités.
Créer d'abord le compte dans auth-service et utiliser l'UUID retourné ; ne pas
confondre nom d'utilisateur et UUID.

## Tests

```powershell
.\.venv\Scripts\python.exe scripts/check_api_contracts.py
.\.venv\Scripts\python.exe scripts/check_orchard_api.py
```

Le premier contrôle nécessite PyYAML et jsonschema (installés dans le job CI).
Le second teste les API réelles avec deux exploitants et un agronome : absence
de fuite, affectation/révocation, nulls, géométries, imports répétés, conflits et
rollback. Ses données sont explicitement synthétiques et isolées, puis retirées ;
elles ne sont jamais écrites dans les jeux scientifiques. Il utilise le compte
administrateur local et nettoie uniquement les comptes/sources qu'il a créés.

Le build Maven exécute dix tests ciblés : validation géométrique, contrôle REST
et validation cryptographique JWT via un véritable point JWKS de test.
Les tests HTTP PostGIS couvrent les migrations et requêtes SQL réelles. Le job
GitHub `orchard-checks` exécute ce parcours sur un clone sans données privées.
