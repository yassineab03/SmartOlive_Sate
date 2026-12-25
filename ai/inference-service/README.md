# Service d’inférence NDVI

FastAPI expose le **GRU_50 de l’expérience active** indiquée dans
`docs/RECHERCHE_ACTIVE.json`. Il prévoit un seul mois à partir de six mois
consécutifs réellement observés. Aucun accès aux bases métier ni entraînement.
Le futur analysis-service lui transmettra les observations autorisées.

## Préparer le paquet du modèle

Depuis la racine du dépôt, avec le venv de recherche possédant les artefacts et les dépendances de service installées :

```powershell
.\.venv\Scripts\python.exe ai/inference-service/tools/prepare_artifacts.py
```

Le script vérifie que GRU_50 reste parmi les meilleurs modèles de validation.
Les budgets GRU 50/100/150 sont à égalité ici : le budget le plus court documenté
est retenu. Le test ne sert pas au choix. Les fichiers de recherche restent intacts.
L’export refuse d’écraser un paquet existant ; pour une autre version, utiliser
`--output <nouveau-dossier>` et configurer `MODEL_DIR`/`INFERENCE_MODEL_DIR`.

`artifacts/` contient `weights.pt`, `normalization.json`, `manifest.json` et,
après vérification, `parity_report.json`. Ce dossier est ignoré par Git. Transmettre
le paquet complet aux autres postes par le stockage de l’équipe. Les empreintes
garantissent la cohérence du paquet, pas son authenticité auprès d’un tiers.
L’export seul requiert joblib/scikit-learn du venv de recherche ; le service n’en
dépend pas. Il charge uniquement les tenseurs PyTorch avec `weights_only=True`.

## Lancer localement

```powershell
.\.venv\Scripts\python.exe -m pip install -r ai/inference-service/requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir ai/inference-service --host 127.0.0.1 --port 8000
```

`MODEL_DIR` : dossier du paquet (défaut `ai/inference-service/artifacts`).
`INFERENCE_THREADS` : threads CPU, 2 par défaut, entre 1 et 32.
Le modèle est chargé une fois au démarrage et passé en `eval` ; l’inférence utilise
`torch.inference_mode`. Un paquet absent, altéré ou incompatible empêche le démarrage.

## Docker

Après préparation du paquet, depuis la racine :

```powershell
docker compose --profile inference up -d --build --wait inference-service
Invoke-RestMethod http://127.0.0.1:8000/health
```

Le profil est optionnel. Le paquet est monté en lecture seule dans `/models`.
`INFERENCE_MODEL_DIR` peut remplacer le chemin du paquet ; `INFERENCE_PORT`
remplace le port local 8000. Le service tourne sous UID 10001 avec des roues PyTorch
CPU ; aucun dataset ni artefact de recherche n’est copié dans l’image.

L’API est un service interne sans authentification propre à cette étape. Le port
local est lié à 127.0.0.1 et aucun CORS navigateur n’est activé. En déploiement,
limiter son réseau au service d’analyse et supprimer le port publié si inutile.
Ne pas publier directement cette API sur Internet.

## Contrat v1

- `GET /health` : modèle chargé et version.
- `GET /model-info` : contrat de caractéristiques, version et horizon.
- `POST /predict` : une parcelle/séquence par requête.
- `/docs` et `/openapi.json` : documentation et schéma. Un export versionné est
  conservé dans `openapi.json` pour la prochaine intégration.

Exemple : `examples/request.json` contient six observations **réelles** extraites
de la recherche ; `examples/response.json` contient leur résultat vérifié.

```powershell
$body = Get-Content ai/inference-service/examples/request.json -Raw
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/predict -ContentType application/json -Body $body
```

Chaque observation contient `month` au format YYYY-MM, `ndvi`, `savi`, `red`,
`nir` et `accepted: true`. Les six mois doivent être distincts, consécutifs,
chronologiques et terminés au moment de l’appel. Aucun mois n’est rempli.
Les inconnues et les mesures rejetées sont refusées avec HTTP 422.
L’analyse-service devra vérifier l’autorisation de parcelle, la provenance et
la disponibilité effective des acquisitions ; cette API ne peut pas certifier
qu’un client fournit des observations réelles.

Les entrées utilisent la même radiométrie calibrée que le dataset actif : rouge
et NIR sont des réflectances et non des DN ni des pourcentages. Le NDVI doit être
dans [-1,1], rouge/NIR non négatifs, et toutes les mesures numériques finies.
Les booléens ou chaînes en guise de nombres sont refusés. Aucune borne SAVI ni
borne supérieure arbitraire de réflectance n’est ajoutée à la calibration source.
Le client reste responsable des unités ; elles ne sont pas détectables à coup sûr.

Le serveur calcule `sin(2*pi*mois/12)` et `cos(2*pi*mois/12)`, puis forme les
caractéristiques dans cet ordre exact : `[NDVI, savi, red, nir, month_sin, month_cos]`.
Il reproduit les arrondis float32 avant/après StandardScaler et la transformation
inverse de la cible, sans réestimer de paramètres.

Réponse : `target_month`, `predicted_ndvi`, `model_version`,
`preprocessing_version`, `horizon_months: 1`, `warnings`.
Le résultat n’est pas écrêté artificiellement ; un avertissement signale une
sortie hors [-1,1]. Aucun intervalle de confiance ni diagnostic n’est inventé.
HTTP 503 indique une inférence impossible, sans prédiction de secours.

## Vérifications

```powershell
.\.venv\Scripts\python.exe -m pytest ai/inference-service/tests -q
.\.venv\Scripts\python.exe ai/inference-service/tools/verify_research_parity.py
.\.venv\Scripts\python.exe ai/inference-service/tools/verify_research_parity.py --url http://127.0.0.1:8000
```

Les tests unitaires créent des artefacts synthétiques marqués comme tels, uniquement
pour tester le contrat et les erreurs. Ils ne mesurent pas la qualité scientifique.
Le contrôle de concordance séparé utilise les vrais poids, la vraie classe du
pipeline de recherche et ses scalers, des fenêtres réelles sur test et parcelles
réservées, ainsi que les prédictions historiques enregistrées. Il contrôle aussi
les tenseurs et la dénormalisation avec tolérance absolue 1e-6 NDVI.
`--url` vérifie en plus le service HTTP Docker et sa version de modèle.

## Limites et suite

Évaluation rétrospective, absence de labels de stress et d’intervalle calibré.
La performance hors domaine et sur des exploitations nouvelles reste à valider.
La prochaine tâche est analysis-service : sélectionner six mois acceptés via
orchard-service, appeler `/predict`, enregistrer résultat/version/provenance,
puis exposer la consultation à la gateway. Cette livraison ne développe pas ces routes.

## État de validation de cette livraison

Le service Docker est démarré sur `http://127.0.0.1:8000`.
29 tests réussissent sous Windows et dans l'image Linux. La concordance HTTP
avec la recherche est vérifiée sur 24 fenêtres réelles. Voir `VALIDATION.md`.
`tested-versions.json` décrit le venv Windows ;
`requirements-linux-cpu.lock.txt` conserve les dépendances exactes du conteneur
testé. Ce dernier est un instantané Linux/Python 3.12 CPU, pas une dépendance
pour Windows. Le Dockerfile emploie les plages de compatibilité de requirements.txt ;
une nouvelle résolution doit repasser le contrôle de concordance.
