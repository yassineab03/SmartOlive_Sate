# Démarrer sur un autre poste

## Dépôt et outils

Prévoir Git et Docker Desktop pour l'infrastructure, Python pour les contrôles
de recherche. Node.js et Java 21 seront nécessaires pour les applications.
Leurs versions précises seront fixées avec les fichiers de build et Dockerfiles.

Après fusion des changements dans `dev` (ou sélectionner la branche
`feature/auth-service` pour tester l'authentification tant que sa PR n'est pas fusionnée) :

```powershell
git clone https://github.com/yassineab03/SmartOlive_Sate.git
cd SmartOlive_Sate
git switch dev
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ai/research/requirements.txt
.\.venv\Scripts\python.exe scripts/check_structure.py
New-Item -ItemType Directory -Force ai/research/tmp
.\.venv\Scripts\python.exe ai/research/tools/test_causal_satellite_preparation.py
.\scripts\setup-env.ps1
docker compose up -d --wait
docker compose exec -T postgres bash /opt/olivesmart/check-access.sh
```

Utiliser `dev` comme base des nouvelles branches de travail. Le démarrage Docker
ne nécessite ni Python ni les données IA ; les commandes Python ci-dessus sont
destinées à la recherche. Voir [le guide Docker](ENVIRONNEMENT_DOCKER.md).
`requirements-lock.txt` est l'instantané historique du poste Windows ; le fichier
`requirements.txt` sert à résoudre les dépendances sur le nouveau poste.
Le contrôle des notebooks et les fixtures causales ne téléchargent aucune donnée.

## Données et résultats

Les nouveaux artefacts sont exclus de Git. Les anciens déjà suivis restent
versionnés pour préserver l'existant ; ils ne représentent pas la totalité de
l'historique enrichi actif. Un clone seul ne suffit donc pas à exécuter 01 et 02.

Pour reproduire l'état actuel, Yassine doit transmettre les dossiers complets
`data/` et `outputs/` de `ai/research/` par le stockage partagé choisi par l'équipe.
Le dossier `output/` contient les rapports et peut également être partagé.
Conserver les chemins relatifs et les manifestes ; ne pas fusionner les tâches
Sentinel-2, Fès et OLEA-PRED dans une même table d'apprentissage.
Exemple d'archive depuis la racine du dépôt :

```powershell
Compress-Archive -Path ai/research/data, ai/research/outputs, ai/research/output -DestinationPath OliveSmart_artefacts_locaux.zip
```

Sur un clone neuf, extraire cette archive dans `ai/research/` puis vérifier :

```powershell
.\.venv\Scripts\python.exe ai/research/tools/verify_improved_satellite.py
.\.venv\Scripts\python.exe ai/research/tools/execute_pipeline_notebooks.py
.\.venv\Scripts\python.exe ai/research/tools/test_notebook_handoff.py
```

Le notebook 02 ne réentraîne pas par défaut. Le téléchargement terrain peut être
refait avec `ai/research/tools/import_benchmark_sources.py`, mais il ne restaure
pas à lui seul tous les artefacts satellite enrichis et les modèles entraînés.
Ne pas transmettre `.venv`, `.env`, les jetons ou les clés privées.
