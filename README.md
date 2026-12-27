# OliveSmart

Monorepo de l'équipe : **Yassine, Amine et Soufiane**. Le dépôt GitHub existant
est conservé : https://github.com/yassineab03/SmartOlive_Sate.

```text
frontend/                     Next.js / React, connexion et historiques implémentés
backend/
  api-gateway/                Spring Cloud Gateway et validation JWT implémentées
  auth-service/               Comptes et authentification Spring Security
  orchard-service/            Parcelles, import et droits d'accès implémentés
  analysis-service/           Calcul et stockage des prévisions NDVI implémentés
ai/
  research/                   Recherche IA existante et ses deux notebooks
  inference-service/          API FastAPI GRU et prétraitement vérifiés
infra/                        Initialisation et contrôles des bases Docker
docs/                         Guides communs
scripts/                      Contrôles du dépôt
.github/workflows/ci.yml       Vérifications recherche et bases de données
compose.yaml                  PostgreSQL/PostGIS et trois bases isolées
```

## Ce qui fonctionne déjà

La recherche IA et ses résultats sont conservés dans `ai/research/`.
Les données et les modèles sont toujours présents sur le poste de Yassine.
Les deux notebooks sont les seuls notebooks actifs :

1. [Nettoyage et préparation](ai/research/01_nettoyage_pretraitement.ipynb).
2. [Entraînement et résultats](ai/research/02_entrainement_resultats.ipynb).

Le notebook 02 conserve `RUN_TRAINING=False` par défaut. La migration ne relance
pas l'entraînement. Les chemins fonctionnent depuis la racine du dépôt et depuis
`ai/research/`. L'environnement `.venv` existant reste à la racine.

Le modèle satellite prévoit **le NDVI du mois suivant à partir de six mois
observés**. Il ne fournit pas actuellement une prévision validée sur plusieurs
années ni un diagnostic de stress hydrique.

## Vérifier sur ce poste

La supervision locale optionnelle (Prometheus **9091**, Grafana **3001**) est
décrite dans [le guide de supervision](infra/monitoring/README.md). Elle utilise
des fichiers Compose et des volumes dédiés, avec des endpoints de métriques
authentifiés. Elle ne modifie pas les autres projets du poste.

Depuis la racine, dans PowerShell :

```powershell
.\.venv\Scripts\python.exe scripts/check_structure.py
.\.venv\Scripts\python.exe ai/research/tools/test_causal_satellite_preparation.py
.\.venv\Scripts\python.exe ai/research/tools/execute_pipeline_notebooks.py
.\.venv\Scripts\python.exe ai/research/tools/test_notebook_handoff.py
```

Les deux dernières commandes nécessitent les données locales complètes.
Pour installer la recherche sur un autre poste, voir
[le guide de démarrage](docs/DEMARRAGE_EQUIPE.md). Les bibliothèques de recherche
ne sont pas les futures dépendances minimales du service FastAPI.

## Équipe et suite du travail

`main` : version stable ; `dev` : intégration ; une branche par tâche, puis PR
vers `dev`, revue et contrôles avant fusion. Une livraison validée passe ensuite
de `dev` vers `main`. Voir [le flux Git](docs/FLUX_GIT.md).

## Environnement Docker partagé

Avec Docker Desktop démarré en mode conteneurs Linux, depuis la racine :

```powershell
.\scripts\setup-env.ps1
docker compose up -d --wait
docker compose exec -T postgres bash /opt/olivesmart/check-access.sh
```

Le script crée `.env` avec cinq mots de passe aléatoires sans écraser un fichier
existant. Il ne se lance qu'à la première préparation. PostgreSQL/PostGIS possède
un volume persistant et trois bases avec des comptes distincts pour auth, orchard
et analysis. [Guide Docker et connexions](docs/ENVIRONNEMENT_DOCKER.md).

## Authentification

Le service Spring Boot d'authentification est implémenté. Pour l'ajouter aux bases :

```powershell
.\scripts\setup-auth.ps1
docker compose --profile auth up -d --build --wait
```

API locale : `http://localhost:8081`. Le profil local crée l'administrateur défini
dans `.env`. Les mots de passe et clés ne sont pas versionnés.
[Démarrage, contrat et tests auth-service](backend/auth-service/README.md).
## Parcelles et historiques

`orchard-service` expose les parcelles autorisées et leurs observations annuelles.
Les contrats communs de l'équipe sont dans [docs/contracts](docs/contracts/README.md).

```powershell
docker compose --profile orchard up -d --build --wait
.\.venv\Scripts\python.exe scripts/import_orchard_data.py
```

L'import nécessite les fichiers enrichis locaux et ne crée aucune affectation
d'accès automatiquement. [Guide orchard-service](backend/orchard-service/README.md).
La gateway, le frontend et FastAPI sont implémentés. Analysis-service est implémenté ; ses routes gateway et les écrans de prévision restent à intégrer.
Voir [les priorités](docs/PRIORITES.md).

Authentification retenue : **Spring Boot + Spring Security**, avec un
`auth-service` dédié et des JWT signés. Le service possède les comptes et les
rôles ; la gateway et les services métier valident les accès. Voir
[la conception de l'authentification](docs/AUTHENTIFICATION.md).

Documentation scientifique : [recherche](ai/research/README.md) et
[importation des données](ai/research/IMPORT_DONNEES.md).
Rapports locaux : `ai/research/output/` ; résultats et modèles :
`ai/research/outputs/`. Les nouveaux artefacts volumineux restent hors de Git ;
un clone seul ne contient pas toutes les données actives.

## Inférence NDVI

Le service FastAPI est implémenté dans [ai/inference-service](ai/inference-service/README.md).
Il prévoit le NDVI du mois suivant à partir de six mois acceptés, sans diagnostic
de stress ni interpolation. Préparer les artefacts avec le venv de recherche :

```powershell
.\.venv\Scripts\python.exe ai/inference-service/tools/prepare_artifacts.py
docker compose --profile inference up -d --build --wait inference-service
.\.venv\Scripts\python.exe ai/inference-service/tools/verify_research_parity.py --url http://127.0.0.1:8000
```

Un export déjà préparé est conservé ; ne pas relancer sa création dans le même
dossier non vide. Le contrat OpenAPI est dans `ai/inference-service/openapi.json`.
La gateway et le frontend n'exposent pas encore les prévisions : prochaine tâche,
analysis-service, persistance des résultats puis intégration de l'interface.

## Service d’analyse des prévisions

Le service Java calcule et conserve les prévisions avec leurs entrées et versions.
Voir [backend/analysis-service/README.md](backend/analysis-service/README.md) et son
contrat OpenAPI. Démarrage :

```powershell
docker compose --profile analysis up -d --build --wait analysis-service
.\.venv\Scripts\python.exe backend/analysis-service/tools/check_analysis_api.py
```

Le service est accessible localement sur 8083. Les nouvelles routes forecasts
ne sont pas encore ajoutées à la gateway ni au frontend : prochaine intégration.


## Prévisions depuis l'interface

Le calcul et l'historique versionné des prévisions sont intégrés dans les fiches
parcelles. Le parcours complet Next.js → Gateway → Analysis → FastAPI est
disponible avec :

```powershell
docker compose -f compose.yaml -f compose.full.yaml --profile full up -d --build --wait
```

Préparer auparavant `.env`, les données Orchard et les artefacts d'inférence
selon leurs guides. Ouvrir http://127.0.0.1:3000 avec un compte réel et une
parcelle affectée. Voir [le guide frontend](frontend/README.md) et
[la validation de l'intégration](docs/VALIDATION_PREVISIONS.md).
