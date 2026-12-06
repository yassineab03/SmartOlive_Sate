# OliveSmart

Monorepo de l'équipe : **Yassine, Amine et Soufiane**. Le dépôt GitHub existant
est conservé : https://github.com/yassineab03/SmartOlive_Sate.

```text
frontend/                     Next.js / React, à développer
backend/
  api-gateway/                Spring Cloud Gateway, à développer
  auth-service/               Comptes et authentification Spring Security
  orchard-service/            Parcelles et observations, à développer
  analysis-service/           Prévisions et signalements, à développer
ai/
  research/                   Recherche IA existante et ses deux notebooks
  inference-service/          API FastAPI, à développer
infra/                        Préparation de l'infrastructure Docker
docs/                         Guides communs
scripts/                      Contrôles du dépôt
.github/workflows/ci.yml       Vérifications automatiques de la recherche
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

Les applications web et microservices sont des emplacements documentés, pas
encore des applications exécutables. Docker Compose, les protections GitHub et
les contrats API restent à configurer. Voir [les priorités](docs/PRIORITES.md).

Authentification retenue : **Spring Boot + Spring Security**, avec un
`auth-service` dédié et des JWT signés. Le service possède les comptes et les
rôles ; la gateway et les services métier valident les accès. Voir
[la conception de l'authentification](docs/AUTHENTIFICATION.md).

Documentation scientifique : [recherche](ai/research/README.md) et
[importation des données](ai/research/IMPORT_DONNEES.md).
Rapports locaux : `ai/research/output/` ; résultats et modèles :
`ai/research/outputs/`. Les nouveaux artefacts volumineux restent hors de Git ;
un clone seul ne contient pas toutes les données actives.
