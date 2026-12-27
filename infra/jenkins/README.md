# Outils CI OliveSmart pour Jenkins Linux

Le pipeline et le job `olivesmart-dev` sont décrits dans
[`PIPELINE.md`](PIPELINE.md). Le `Jenkinsfile` se trouve à la racine du dépôt.
La préparation de Buildx, isolée au workspace, est décrite dans
[`BUILDX.md`](BUILDX.md).

Ces environnements complètent le Jenkins existant sans modifier ses installations
globales, plugins, credentials ou autres projets. Les outils sont disponibles dans
trois images propres à OliveSmart ; ils ne sont pas installés dans le PATH global
du contrôleur Jenkins.

| Image | Outils |
| --- | --- |
| `olivesmart-ci-frontend:1` | Node.js 24, npm, dépendances du lockfile frontend, Playwright et Chromium Linux |
| `olivesmart-ci-python:1` | Python 3.12, runtime CPU verrouillé de l’inférence, pytest, HTTPX et pytest-cov |
| `olivesmart-ci-sonar:1` | SonarScanner CLI Linux, à partir de l’image officielle SonarSource |

Les bases des trois Dockerfile sont figées par digest. La version du navigateur
est installée par le Playwright du `frontend/package-lock.json`. Reconstruire
l’image frontend si ce lockfile change. L’inférence conserve les versions du
`requirements-linux-cpu.lock.txt` ; ce travail n’entraîne aucun modèle.

## Construire depuis Windows

Dans PowerShell à la racine du dépôt :

```powershell
cd C:\Users\ASUS\Desktop\emsi2\MICROSERVICES\SmartOlive_Sate
docker compose -f compose.ci-tools.yaml config --quiet
docker compose -f compose.ci-tools.yaml build
```

Ce fichier Compose est indépendant de `compose.yaml` et `compose.full.yaml`.
Il ne publie aucun port, ne crée aucun service persistant et ne déploie pas
l’application. Ne pas utiliser `up` : les images servent à des tâches ponctuelles.
Les services frontend/Python ont un réseau désactivé dans ce fichier, suffisant
pour contrôler les versions. Le lanceur Jenkins utilise le réseau Docker normal
pour les installations de paquets et les accès aux services d’analyse.

Contrôles rapides depuis la même racine :

```powershell
docker compose -f compose.ci-tools.yaml run --rm --no-deps frontend-tools node --version
docker compose -f compose.ci-tools.yaml run --rm --no-deps frontend-tools npm --version
docker compose -f compose.ci-tools.yaml run --rm --no-deps python-tools python --version
docker compose -f compose.ci-tools.yaml run --rm --no-deps sonar-tools sonar-scanner --version
```

## Vérifier depuis Jenkins

Avec Docker Desktop, Jenkins et SonarQube démarrés, exécuter depuis la racine Windows :

```powershell
.\.venv\Scripts\python.exe .\scripts\check_jenkins_tools.py
```

Le script utilise uniquement la bibliothèque standard Python côté Windows. Il crée
un workspace `olivesmart-tools-check-<identifiant unique>` dans le conteneur
`jenkins`, y copie le lanceur et les seuls fichiers nécessaires, puis exécute :

- Node.js/npm/Playwright et un véritable rendu Chromium sans accès à un site externe ;
- Python 3.12/PyTorch CPU et les tests synthétiques existants de l’inférence ;
- la commande de version SonarScanner Linux ;
- la consultation du statut SonarQube depuis un conteneur d’outils.

Les vérifications frontend et Python sont exécutées en parallèle, au maximum à deux.
Les rapports sont écrits dans `.runtime/jenkins-tools-validation/` sur Windows.
Le workspace temporaire est supprimé après l’essai ; aucun job existant n’est
modifié. Les tests synthétiques valident le logiciel, pas la qualité scientifique
du modèle. Aucune analyse Sonar authentifiée n’est lancée à cette étape.

## Utilisation dans le futur Jenkinsfile

Le lanceur `infra/jenkins/run-tool.sh` fonctionne sur le Jenkins Linux actuel :

- Docker CLI : `/var/jenkins_home/tools/tp30-27.5.1/bin/docker` ;
- volume Jenkins : `jenkins_home` ;
- workspace sous `/var/jenkins_home/workspace/` ;
- même UID/GID que l’utilisateur Jenkins dans les conteneurs de travail.

Il utilise `volume-subpath` pour partager uniquement le workspace du build,
sans monter le socket Docker dans les conteneurs d’outils. Cela évite de supposer
qu’un chemin Linux interne à Jenkins est directement un chemin Windows visible
par le moteur Docker. Les fichiers générés restent accessibles à Jenkins pour
l’archivage des rapports.

Exemples d’étapes **Linux** dans un workspace OliveSmart :

```groovy
dir('frontend') {
    sh 'sh ../infra/jenkins/run-tool.sh frontend npm ci'
    sh 'sh ../infra/jenkins/run-tool.sh frontend npm run typecheck'
    sh 'sh ../infra/jenkins/run-tool.sh frontend npm run lint'
    sh 'sh ../infra/jenkins/run-tool.sh frontend npm run build'
    sh 'sh ../infra/jenkins/run-tool.sh frontend npm test -- --workers=2'
}

sh 'sh infra/jenkins/run-tool.sh python python -m pytest ai/inference-service/tests -q --junitxml=reports/inference.xml'
sh 'sh infra/jenkins/run-tool.sh sonar sonar-scanner --version'
```

Le contrôleur possède actuellement deux exécuteurs et un autre agent Windows est
réservé à Clinilink. Le futur pipeline devra sélectionner explicitement Linux et
gérer sa concurrence. Le `Jenkinsfile` affiche six branches par composant et utilise
`with-ci-slot.sh` pour limiter les commandes actives à deux dans son workspace ;
ce lanceur d’outils ne change pas les exécuteurs. Chaque conteneur est plafonné par défaut
à deux CPU et 2 Gio ; ajustements possibles via `OLIVESMART_CI_CPUS` et
`OLIVESMART_CI_MEMORY`. Les limites ne réservent pas cette mémoire : vérifier la
consommation réelle avant d’augmenter le parallélisme.

Pour un autre Jenkins, les chemins sont adaptables via `OLIVESMART_DOCKER_CLI`,
`OLIVESMART_JENKINS_VOLUME` et `JENKINS_HOME`. Ce lanceur est prévu pour un home
Jenkins conservé dans un volume Docker nommé, comme l’installation actuelle.

## SonarQube et secrets

Les configurations des six modules et le script de provisionnement sont dans
[`../sonar/README.md`](../sonar/README.md). La création des projets et des tokens
nécessite un accès administrateur SonarQube ; elle n’est pas réalisée par la
validation des outils ci-dessus. Utiliser une configuration OliveSmart dédiée avec
`SONAR_HOST_URL=http://host.docker.internal:9999`. Injecter `SONAR_TOKEN` avec
les credentials Jenkins : le lanceur transmet son nom d’environnement, jamais sa
valeur en argument. Ne pas ajouter de token dans ce dossier ou dans Git.
Les anciens chemins de scanners Windows et les installations des autres projets
restent inchangés.

Références : [Jenkins Docker Pipeline](https://www.jenkins.io/doc/book/pipeline/docker/)
et [SonarScanner CLI](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/scanners/sonarscanner).

## Validation réalisée sur cette installation

- Node.js `24.24.0`, npm `11.21.3`, Playwright `1.66.0`.
- Chromium `160.0.8195.19` : lancement et rendu HTML réussis depuis Jenkins.
- Python `3.12.16`, PyTorch `2.16.0+cpu`, pytest `9.0.2`, HTTPX `0.28.1`.
- Tests existants de l’inférence : **29 réussis**. Un avertissement de dépréciation
  Starlette/HTTPX est présent ; aucun test n’a été désactivé.
- SonarScanner CLI Linux `8.1.0.6389` : commande de version réussie.
- SonarQube `26.12.0.136340` accessible depuis les outils, statut `UP`.
- Deux branches indépendantes frontend/Python exécutées depuis le conteneur Jenkins.
- Refus vérifié du home Jenkins, du répertoire parent des workspaces et d’un chemin
  avec traversée `..` comme cibles de montage.

Il s’agit de la préparation et validation des outils, pas encore de l’exécution
d’un job CI/CD OliveSmart ni d’une analyse SonarQube authentifiée.
