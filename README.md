# Smart Olive — OliveSmart 🌿

**Suivi satellitaire des oliveraies marocaines et prévision mensuelle du NDVI.**

OliveSmart permet de consulter ses parcelles sur une carte, de suivre leur historique de végétation et de calculer une prévision du NDVI du mois suivant. Le projet associe une application web, une architecture microservices Java/Python et un modèle Deep Learning GRU.

Le **NDVI** (*Normalized Difference Vegetation Index*, indice de végétation par différence normalisée) renseigne sur la végétation observée par satellite. Il ne constitue pas, à lui seul, un diagnostic de maladie ou de stress hydrique.

## 🎥 Vidéo de démonstration

> **Emplacement réservé à la vidéo du projet.**
> La démonstration présentera la connexion, la carte des parcelles, l’historique annuel du NDVI, le calcul d’une prévision et les tableaux de bord de supervision.
>
> **Vidéo : à ajouter par l’équipe.**
Pour intégrer la vidéo sur GitHub, éditer cette section et y déposer un fichier vidéo compatible avec GitHub, ou remplacer la dernière ligne par un lien vers son hébergement.









## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture et microservices](#architecture-et-microservices)
- [Stack technique](#stack-technique)
- [Structure du dépôt](#structure-du-dépôt)
- [Démarrage avec Docker](#démarrage-avec-docker)
- [Données et modèle IA](#données-et-modèle-ia)
- [Pipeline CI/CD](#pipeline-cicd)
- [Supervision](#supervision)
- [Tests et validation](#tests-et-validation)
- [Captures de l’application](#captures-de-lapplication)
- [Contribution](#contribution)
- [Équipe et documentation](#équipe-et-documentation)

## Fonctionnalités

- **Authentification et profils** : connexion, renouvellement de session, modification du nom affiché et du mot de passe.
- **Gestion des accès** : rôles administrateur, agronome et exploitant ; affectation des parcelles aux utilisateurs autorisés.
- **Parcelles et cartographie** : liste paginée, géométries et visualisation sur une carte interactive.
- **Historique satellitaire** : consultation des observations mensuelles par année, avec conservation explicite des mois sans mesure.
- **Prévision NDVI** : estimation du mois suivant à partir de six mois consécutifs de données acceptées.
- **Historique des prévisions** : consultation des résultats enregistrés, des observations utilisées et des versions du modèle et du prétraitement.
- **Administration des données** : import des données réelles et gestion des affectations par API administrateur.
- **Supervision** : suivi de la disponibilité, des requêtes HTTP, des ressources et des inférences dans Grafana.

Les prévisions sont intégrées dans les fiches parcelles. Une requête incomplète ne déclenche aucune interpolation ni prédiction de secours. Le modèle actuel réalise une prévision glissante à un mois ; il n’est pas validé pour prévoir plusieurs années à l’avance.

## Architecture et microservices

Le backend comprend **quatre services applicatifs et une API Gateway**. Le frontend constitue un sixième composant applicatif, construit et testé séparément dans le pipeline.

```mermaid
flowchart TD
    User[Utilisateur / navigateur] --> Web[Frontend Next.js et BFF]
    Web --> Gateway[API Gateway]
    Gateway --> Auth[auth-service]
    Gateway --> Orchard[orchard-service]
    Gateway --> Analysis[analysis-service]
    Analysis -->|Observations et contrôle des droits| Orchard
    Analysis -->|Six mois acceptés| Inference[inference-service / FastAPI / GRU]
    Auth --> AuthDB[(Base auth)]
    Orchard --> OrchardDB[(Base orchard / PostGIS)]
    Analysis --> AnalysisDB[(Base analysis)]
```

| Composant | Responsabilité | Stockage |
|---|---|---|
| **Frontend / BFF** | Interface, carte, courbes et session navigateur ; appels à la Gateway depuis le serveur Next.js. | Sessions en mémoire sur une instance. |
| **api-gateway** | Routage des API et validation des JWT et des rôles. | Aucune base métier. |
| **auth-service** | Comptes, authentification, profils, mots de passe et renouvellement des sessions. | Base PostgreSQL `auth` et volume des clés de signature. |
| **orchard-service** | Parcelles, observations, sources d’import et autorisations d’accès. | Base PostgreSQL/PostGIS `orchard`. |
| **analysis-service** | Sélection des six mois, orchestration du calcul et enregistrement des prévisions. | Base PostgreSQL `analysis`. |
| **inference-service** | Chargement du GRU, prétraitement et calcul du prochain NDVI. | Paquet du modèle monté en lecture seule ; aucune base métier. |

### Communication entre les services

Les échanges métier sont **synchrones, en HTTP/REST et JSON**. Les noms de services Docker assurent la résolution réseau entre les conteneurs. Le parcours actuel ne nécessite ni RabbitMQ ni Kafka.

1. Le navigateur envoie la demande au BFF Next.js ; les jetons restent côté serveur.
2. La Gateway valide le JWT et dirige la requête vers le service concerné.
3. Pour une prévision, Analysis demande à Orchard les observations accessibles à l’utilisateur.
4. Analysis transmet les six mois à FastAPI, qui renvoie le NDVI prédit et ses versions.
5. Analysis recontrôle l’accès et conserve le résultat avant de le renvoyer à l’interface.

Une consultation de prévision enregistrée ne relance pas le modèle. Le `requestId` permet de reprendre une demande sans créer plusieurs résultats en base. Des appels simultanés peuvent néanmoins lancer plusieurs inférences avant le premier enregistrement.

Chaque service utilise **sa propre base et son propre compte applicatif**, sur une instance PostgreSQL commune. Aucun service ne lit directement les tables privées d’un autre. Spring Security valide les JWT signés par Auth ; Orchard contrôle les affectations aux parcelles.

## Stack technique

| Domaine | Technologies |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript, Leaflet / React Leaflet, Recharts |
| Services Java | Java 21, Spring Boot 4.0.10, Spring Security, Spring JDBC, Flyway, Maven |
| Gateway | Spring Cloud Gateway WebFlux, validation JWT via JWKS |
| Inférence IA | Python 3.12 dans Docker, FastAPI, Uvicorn, PyTorch CPU, NumPy |
| Recherche IA | Deux notebooks, Random Forest, XGBoost, LightGBM, LSTM, GRU et CNN-LSTM, avec des baselines |
| Données | PostgreSQL 16, PostGIS 3.5 |
| Conteneurs | Docker, Docker Compose, Buildx |
| Intégration et qualité | GitHub Actions, Jenkins, SonarQube, JUnit, pytest, Playwright |
| Supervision | Actuator, Micrometer, prometheus-client, Prometheus, Grafana |

Les versions détaillées se trouvent dans les `pom.xml`, `frontend/package.json` et les fichiers de dépendances de `ai/`.

## Structure du dépôt

```text
SmartOlive_Sate/
├── frontend/                    Interface Next.js et BFF
├── backend/
│   ├── api-gateway/             Point d’entrée des API
│   ├── auth-service/            Comptes et authentification
│   ├── orchard-service/         Parcelles, observations et accès
│   └── analysis-service/        Orchestration et historique des prévisions
├── ai/
│   ├── inference-service/       FastAPI et exécution du GRU
│   └── research/                Données, préparation et expériences IA
├── infra/
│   ├── postgres/               Initialisation et isolation des bases
│   ├── jenkins/                Outils et scripts du pipeline
│   ├── sonar/                  Analyses de qualité
│   └── monitoring/             Prometheus et tableaux de bord Grafana
├── deploy/                     Déploiement et vérification des Quality Gates
├── docs/                       Contrats API, guides et recettes
├── scripts/                    Configuration locale, import et contrôles
├── .github/workflows/          Contrôles GitHub Actions
├── compose.yaml                Configuration applicative de base
├── compose.full.yaml           Intégration de la pile complète
├── compose.monitoring.yaml     Supervision locale
└── Jenkinsfile                 Pipeline parallèle par composant
```

## Démarrage avec Docker

### Prérequis

- Git et Docker Desktop démarré en mode **conteneurs Linux**, avec Docker Compose v2.
- PowerShell pour les scripts de configuration présentés ci-dessous.
- Les données scientifiques et le paquet du modèle pour utiliser le parcours réel complet.
- Python pour les scripts d’import et les vérifications scientifiques. Java et Node.js ne sont pas nécessaires sur le poste pour construire la pile avec Docker ; ils sont fournis par les images de build.

**Toutes les commandes ci-dessous s’exécutent depuis la racine `SmartOlive_Sate/`, sauf indication contraire.**

### 1. Cloner et sélectionner la branche d’intégration

```powershell
git clone https://github.com/yassineab03/SmartOlive_Sate.git
cd SmartOlive_Sate
git switch dev
git pull --ff-only origin dev
```

### 2. Préparer la configuration locale

Sur un clone neuf :

```powershell
.\scripts\setup-env.ps1
.\scripts\setup-auth.ps1
```

Le premier script crée `.env` avec des mots de passe aléatoires ; le second complète les paramètres d’authentification manquants. **Si `.env` existe déjà, conserver ce fichier et ne pas relancer `setup-env.ps1`.** Les identifiants de l’administrateur initial sont définis par `AUTH_BOOTSTRAP_ADMIN_EMAIL` et `AUTH_BOOTSTRAP_ADMIN_PASSWORD`. Aucun mot de passe n’est publié dans ce dépôt.

### 3. Récupérer les données et le modèle

Un clone ne contient pas tous les fichiers scientifiques volumineux. Récupérer auprès de l’équipe :

- les jeux de données préparés dans `ai/research/data/`, notamment les géométries et l’historique mensuel enrichi ;
- le paquet complet du modèle dans `ai/inference-service/artifacts/`, avec les poids, la normalisation et le manifeste.

Voir le [guide de partage des données](docs/DEMARRAGE_EQUIPE.md), le [guide Orchard](backend/orchard-service/README.md) et le [guide d’inférence](ai/inference-service/README.md). Les artefacts déjà disponibles doivent être conservés. La préparation du paquet depuis les résultats de recherche est documentée dans le guide d’inférence ; elle ne nécessite pas un nouvel entraînement.

### 4. Démarrer l’application complète

Une fois le paquet du modèle présent :

```powershell
docker compose -f compose.yaml -f compose.full.yaml --profile full up -d --build --wait
docker compose -f compose.yaml -f compose.full.yaml --profile full ps
```

Sur une base neuve, importer ensuite les données réelles avec un environnement Python disponible :

```powershell
python scripts/import_orchard_data.py
python scripts/verify_orchard_data.py
```

Ces deux scripts utilisent la bibliothèque standard Python. Si le venv du projet est déjà installé, `python` peut être remplacé par `.\.venv\Scripts\python.exe`.

Ouvrir **http://127.0.0.1:3000** et utiliser le compte local configuré. Un administrateur peut consulter les parcelles finalisées ; un exploitant ou un agronome doit recevoir une affectation explicite. L’import ne crée pas ces affectations automatiquement.

### Accès locaux par défaut

| Composant | Adresse |
|---|---|
| Application web | http://127.0.0.1:3000 |
| API Gateway | http://127.0.0.1:8080 |
| Auth | http://127.0.0.1:8081 |
| Orchard | http://127.0.0.1:8082 |
| Analysis | http://127.0.0.1:8083 |
| Documentation FastAPI | http://127.0.0.1:8000/docs |
| PostgreSQL | `127.0.0.1:5432` |
| Prometheus, si activé | http://127.0.0.1:9091 |
| Grafana, si activé | http://127.0.0.1:3001 |

Les API métier exigent les droits appropriés. Les ports sont configurables ; les accès publiés sont limités au poste local. L’API d’inférence reste un service interne, à ne pas exposer directement sur Internet.

### Consulter les journaux et arrêter la pile

```powershell
docker compose -f compose.yaml -f compose.full.yaml --profile full logs --tail 100
docker compose -f compose.yaml -f compose.full.yaml --profile full down
```

L’arrêt conserve les volumes. Ne pas ajouter `-v` lors d’un arrêt courant : cette option supprimerait les volumes et leurs données.

Une [démonstration frontend avec données fictives](frontend/README.md) existe aussi pour travailler sur l’interface sans les artefacts scientifiques ; elle est distincte du parcours réel décrit ici.

## Données et modèle IA

L’historique satellitaire actif couvre **2020-2025** sur les oliveraies étudiées au Maroc :

| Élément | Effectif |
|---|---:|
| Polygones de parcelles | 563 |
| Parcelles avec observations exploitables | 561 |
| Mois calendaires | 72 |
| Lignes parcelle-mois | 40 536 |
| Observations valides | 40 280 |
| Mois sans mesure | 256 |

Les six mois d’entrée utilisent le NDVI, le SAVI, les réflectances rouge et proche infrarouge ; le service ajoute les caractéristiques saisonnières du mois et applique la normalisation du modèle.

La recherche compare **Random Forest, XGBoost, LightGBM, LSTM, GRU et CNN-LSTM** à des références. Le **GRU_50** de l’expérience active est sélectionné sur validation et utilisé par FastAPI. Le budget de 50 époques est un plafond ; l’Early Stopping peut arrêter l’entraînement plus tôt.

Pour l’expérience active documentée, graine 42 :

| Évaluation du GRU retenu | RMSE NDVI |
|---|---:|
| Test temporel, sur les mois ultérieurs | 0,06583 |
| Test sur les groupes de parcelles réservés | 0,05762 |

Ces résultats rétrospectifs ne garantissent pas la performance sur toute nouvelle exploitation. Les jeux complémentaires **Olive Tree Drought Stress** et **OLEA-PRED** sont étudiés dans des tâches séparées ; ils ne sont pas fusionnés artificiellement avec la cible satellitaire NDVI.

Deux notebooks structurent la recherche :

1. [Nettoyage et prétraitement](ai/research/01_nettoyage_pretraitement.ipynb).
2. [Entraînement et résultats](ai/research/02_entrainement_resultats.ipynb).

`RUN_TRAINING=False` est conservé par défaut. Le lancement de l’application et le pipeline CI/CD ne réentraînent pas le modèle. Voir la [documentation scientifique](ai/research/README.md) et la [description des imports](ai/research/IMPORT_DONNEES.md).

## Pipeline CI/CD

Les workflows **GitHub Actions** vérifient les changements concernés par les pull requests. Le job Jenkins **`olivesmart-dev`** utilise le `Jenkinsfile` du dépôt et travaille sur `dev`.

```text
Checkout dev → Vérification des outils
                    ↓
        Six branches parallèles
        ├── Frontend : build, tests et SonarQube
        ├── Gateway : build, tests et SonarQube
        ├── Auth : build, tests et SonarQube
        ├── Orchard : build, tests et SonarQube
        ├── Analysis : build, tests et SonarQube
        └── Inférence : tests, couverture et SonarQube
                    ↓
        Validation des six Quality Gates
                    ↓
        Si DEPLOY_TO_DEV=true :
        construction des six images → déploiement local
        → déploiement et vérification de la supervision
```

- **`DEPLOY_TO_DEV=false`**, valeur par défaut : tests et analyses sans déploiement.
- **`DEPLOY_TO_DEV=true`** : construction d’images identifiées par le commit Git et mise à jour de l’environnement local après validation.
- Un test ou un Quality Gate en échec bloque les étapes de déploiement suivantes.
- Les credentials sont fournis par Jenkins ; ils ne sont pas enregistrés dans le `Jenkinsfile`.
- Le déclenchement GitHub configuré utilise un webhook vers Jenkins via ngrok ; l’agent ngrok doit rester actif et son URL cohérente avec le webhook.

Le déploiement actuel s’effectue sur Docker Desktop du poste de développement. Il ne correspond pas à un hébergement public dans le cloud. Voir les guides [Jenkins](infra/jenkins/README.md), [SonarQube](infra/sonar/README.md), [déploiement](deploy/README.md) et [supervision dans Jenkins](infra/monitoring/JENKINS.md).

## Supervision

**Prometheus** collecte les métriques des quatre services Java et de FastAPI. **Grafana** les présente dans un tableau de bord de 11 panneaux : disponibilité, débit HTTP, latence p95, réponses 4xx/5xx, mémoire, CPU et activité du GRU.

Pour ajouter la supervision à l’application locale préparée :

```powershell
.\scripts\setup-monitoring.ps1
docker compose -f compose.yaml -f compose.full.yaml -f compose.metrics.yaml --profile full up -d --build --wait --wait-timeout 300
docker compose -f compose.monitoring.yaml up -d --wait --wait-timeout 180
python scripts/check_monitoring.py
```

- [Cibles Prometheus](http://127.0.0.1:9091/targets) : cinq services applicatifs et Prometheus lui-même, soit six cibles.
- [Tableau de bord Grafana](http://127.0.0.1:3001/d/olivesmart-overview/) : utilisateur local `admin`, mot de passe généré dans `.runtime/monitoring/grafana-password.txt`.
- Les endpoints de métriques sont authentifiés. Les secrets locaux et les volumes doivent être conservés entre les redémarrages.

Une cible `UP` prouve que la collecte répond ; elle ne prouve pas que tous les parcours métier fonctionnent. Les courbes d’inférence nécessitent des calculs réels et une série vide ne signifie pas forcément zéro erreur. Le frontend et PostgreSQL ne sont pas instrumentés dans cette version.

Guide détaillé : [Prometheus et Grafana](infra/monitoring/README.md). Les tests de charge **JMeter sont réalisés séparément en local par Soufiane** ; ils ne sont pas intégrés à chaque exécution Jenkins.

## Tests et validation

| Périmètre | Vérifications |
|---|---|
| Frontend | TypeScript, ESLint, build Next.js, tests Playwright bureau/mobile et BFF. |
| Java | Compilation Maven, tests JUnit, validation des routes, sécurité et couverture. |
| FastAPI | Tests pytest, contrat des entrées/sorties et concordance avec la recherche. |
| Données et accès | Imports, géométries, droits par parcelle et absence de fuite entre utilisateurs. |
| Intégration | Parcours de prévision, idempotence, historique et conservation des résultats. |
| Supervision | Authentification des métriques, cibles Prometheus et configuration Grafana. |

Pour les commandes propres à chaque composant, consulter leurs README. La [recette des prévisions](docs/VALIDATION_PREVISIONS.md) décrit les contrôles de bout en bout. Les tests autonomes et les recettes nécessitant les données réelles sont distingués dans ces guides.

## Captures de l’application

### Prévision et historique — version bureau

![Fiche parcelle et prévision NDVI dans l’application](docs/screenshots/forecast-real-bureau.png)

### Consultation sur mobile

<img src="docs/screenshots/forecast-real-mobile.png" alt="Consultation des prévisions OliveSmart sur mobile" width="320">

## Contribution

Le travail de l’équipe suit le flux **branche de tâche → pull request vers `dev` → revue et contrôles → fusion**. `main` reste la branche stable ; les membres ne poussent pas directement dessus.

Depuis la racine du dépôt, avant une nouvelle tâche :

```powershell
git switch dev
git pull --ff-only origin dev
git switch -c feature/nom-de-la-tache
```

Après les modifications et les vérifications nécessaires :

```powershell
git add chemin/des/fichiers-modifies
git commit -m "Describe the change"
git push -u origin feature/nom-de-la-tache
```

Créer ensuite une **pull request avec `dev` comme branche cible**. Ajouter uniquement les fichiers de la tâche. Ne jamais versionner `.env`, `.runtime/`, les clés privées, les jetons, les mots de passe ou les artefacts scientifiques volumineux. Le passage de `dev` vers `main` fait l’objet d’une livraison distincte, décidée par l’équipe.

## Équipe et documentation

| Membre | Contact |
|---|---|
| **Yassine Abderrazik** | abderrazikyassine6@gmail.com |
| **Soufiane Essaoudi** | essaoudisoufiane@gmail.com |
| **Amine Chekkouri** | chekkouriamine11@gmail.com |

- [Contrats API communs](docs/contracts/README.md)
- [Authentification](backend/auth-service/README.md)
- [Parcelles et imports](backend/orchard-service/README.md)
- [Analyses et historique des prévisions](backend/analysis-service/README.md)
- [Inférence GRU](ai/inference-service/README.md)
- [Gateway](backend/api-gateway/README.md)
- [Frontend](frontend/README.md)
- [Environnement Docker](docs/ENVIRONNEMENT_DOCKER.md)
- [Flux Git](docs/FLUX_GIT.md)

Les sources scientifiques utilisées sont décrites et référencées dans les guides de recherche et d’import. Les données terrain complémentaires gardent leurs propres protocoles et leurs propres limites d’interprétation.
