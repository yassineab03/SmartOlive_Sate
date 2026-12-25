# Validation du service d'inférence

## Livré

- FastAPI : GET /health, GET /model-info, POST /predict ; contrat `openapi.json`.
- Poids GRU et normalisation exportés sans réentraîner ni modifier la recherche.
- Chargement unique, CPU, mode évaluation ; pas d'accès aux bases métier.
- Six mois consécutifs et terminés ; rejet des données manquantes et invalides.
- Erreurs explicites ; aucun remplacement d'une prédiction absente par une valeur fictive.
- Docker non privilégié (UID/GID 10001), artefacts montés en lecture seule,
  port 8000 lié uniquement à 127.0.0.1, profil optionnel `inference`.
- Tests et workflow CI autonome avec fixtures synthétiques, sans données scientifiques.

## Modèle vérifié

`sentinel_enriched_active_20261205-GRU_50-023da3b13129`

GRU à 16 unités cachées ; entrée (1,6,6), sortie (1,1).
Caractéristiques : NDVI, SAVI, rouge, NIR, sinus et cosinus du mois.
Sélection : RMSE de validation, avec égalité entre budgets GRU 50/100/150.
Le choix GRU_50 suit le plus petit budget documenté ; aucun choix sur le test.
Les scalers train sont exportés en JSON, sans joblib à l'exécution de l'API.
Les tenseurs float32 et l'inverse de normalisation reproduisent la recherche.

## Résultats des vérifications

- 29 tests unitaires/intégration API réussis dans le venv Windows.
- Les mêmes 29 tests réussissent avec Python 3.12 dans l'image Linux finale.
- 24 fenêtres réelles, réparties entre test temporel et groupes réservés.
- Tolérance absolue : 1e-06 NDVI.
- Écart maximal API locale / pipeline recherche : 5.960464477539063e-08.
- Écart maximal API / prédictions historiques : 5.353698728782774e-08.
- Écart maximal HTTP Docker / pipeline recherche : 5.960464477539063e-08.
- Écart maximal de normalisation : 4.76837158203125e-07.
- Contrôles de structure du monorepo et des contrats orchard : réussis.
- Contrôle Dockerfile `docker buildx build --check` : réussi sans avertissement.
- Six conteneurs du projet sains après ajout de l'inférence.

Le contrôle de concordance extrait la vraie classe SequenceNet du source de
recherche et utilise les scalers originaux ainsi que les prédictions sauvegardées.
Ce n'est donc pas une comparaison de deux appels à la seule fonction de service.
Le paquet et les exemples peuvent être vérifiés de nouveau avec
`tools/verify_research_parity.py --url http://127.0.0.1:8000`.

Les dépendances TestClient émettent un avertissement de dépréciation sur httpx ;
les tests sont exécutés et réussissent. Une migration vers le transport conseillé
pourra être traitée séparément, sans effet sur l'inférence HTTP déployée.

## Fichiers et lancement

Code : `app/` ; tests : `tests/` ; export : `tools/prepare_artifacts.py` ;
contrôle scientifique : `tools/verify_research_parity.py` ; exemples réels :
`examples/` ; guide : `README.md` ; paramètres et poids locaux : `artifacts/`
(hors Git). Versions du conteneur : `requirements-linux-cpu.lock.txt`.
Compose et `.env.example` contiennent les options du service ; `.env` est inchangé.

```powershell
docker compose --profile inference up -d --build --wait inference-service
```

Documentation interactive : http://127.0.0.1:8000/docs

## Limites et prochaine tâche

Le service reproduit une prévision rétrospectivement évaluée du prochain NDVI.
Il ne certifie ni stress hydrique, ni fiabilité agronomique prospective, ni
prévision pluriannuelle. Il ne crée pas d'intervalle de confiance.
Les autorisations des parcelles et la provenance effective des acquisitions
relèveront d'analysis-service ; cette API interne ne les invente pas.

Prochaine tâche : créer analysis-service, sélectionner six mois acceptés via
orchard, appeler FastAPI, enregistrer prévision/version/provenance dans sa base,
puis ajouter routes gateway et affichage frontend. Aucun de ces composants n'a
été développé dans cette tâche. Le problème LF/CRLF antérieur des parcelles reste
distinct ; les données et historiques n'ont pas été réimportés.

Aucun commit ni push n'a été créé.
