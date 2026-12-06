> Recherche déplacée dans `ai/research/`. Les chemins de données ci-dessous sont relatifs à ce dossier. Pour les commandes des outils, se placer dans ce dossier ; le venv reste à la racine du monorepo. Voir aussi [le guide équipe](../../docs/DEMARRAGE_EQUIPE.md).

# OliveSmart — comparaison satellite et mesures terrain

## Version satellite renforcée

La version `data/processed/sentinel_enriched_2020_2025/` conserve les observations valides originales, ajoute 2020 via Earth Search C1 et recherche les lacunes de 2022 via Planetary Computer Sentinel-2 L2A. Les offsets sont lus dans le XML de chaque produit, avec contrôle de cohérence sur 48 correspondances parcelle-date. Les anciens fichiers et résultats restent conservés. Consulter `status.json` pour l'état réel et `outputs/dataset_improvement/rapport.html` pour les gains mesurés.

Import terminé : **40 280 observations valides**, contre 27 657 auparavant (**+12 623**, soit **+45,6 %**). 2020 ajoute 6 695 mesures ; 2022 passe de 758 à **6 686** mesures, soit environ **99 %** de couverture calendaire. L'historique comporte 72 mois et 563 polygones éligibles, dont 561 avec données exploitables. Profil actif : 19 283 exemples train, 4 904 validation, 4 917 test temporel et 1 241 exemples sur les groupes spatiaux réservés.

Entraînement actif terminé et vérifié : `outputs/benchmarks/sentinel_enriched_active_20261205/`. GRU_50 est sélectionné sur validation ; RMSE 0,06583 sur les onze mois de test et 0,05762 sur les parcelles réservées (baseline : 0,08505 et 0,07428). Ces chiffres ne se comparent pas directement à l'ancien test de trois mois.

Audit avant/après terminé : dix expériences, trois graines sur les dates communes de 2025 et deux découpages historiques. Le pipeline sélectionné sur validation réduit en moyenne la RMSE de 5,4 % en temporel et 4,0 % en spatial sur 2025, mais se dégrade sur 2023 et 2024. Le dataset est plus complet ; une supériorité uniforme du modèle n'est pas démontrée. Toutes les prédictions ont été vérifiées ; voir `outputs/dataset_improvement/rapport.html` pour les gains, dégradations et limites.

Après vérification complète, les étapes finales de **01** activent les entrées améliorées pour **02**. Six mois passés réellement observés servent à une prévision glissante à un mois ; la date de la cible détermine le split, avec contexte passé causal autorisé à travers une frontière. Les groupes spatiaux relient les polygones à moins de 100 m. Les autres datasets terrain gardent leur préparation propre. Les effectifs du tableau plus bas décrivent la **référence v1**, pas la nouvelle préparation satellite ; les effectifs actifs sont dans `data/processed/multidataset/suite_manifest.json`.

Le profil actif respecte 70/15/15 des 72 mois, arrondis à 50/11/11 : train janvier 2020–février 2024, validation mars 2024–janvier 2025, test février–décembre 2025. Pour isoler l'effet des données, l'audit avant/après conserve séparément les anciennes frontières (train jusqu'en juin 2024, validation jusqu'en mars 2025). La validation supplémentaire compare trois graines sur ce découpage d'audit et deux découpages historiques. Les dates déjà consultées restent des tests rétrospectifs ; aucune supériorité ni fiabilité clinique n'est supposée.

```powershell
../../.venv/Scripts/python.exe tools/enrich_satellite_dataset.py --workers 8
../../.venv/Scripts/python.exe tools/prepare_improved_satellite.py
../../.venv/Scripts/python.exe tools/verify_improved_satellite.py
../../.venv/Scripts/python.exe tools/benchmark_satellite_improvement.py
../../.venv/Scripts/python.exe tools/report_dataset_improvement.py
```

Les données restent satellitaires : stabilité historique des cultures à vérifier, absence de labels terrain de stress. Les ajouts ne sont ni interpolés ni synthétiques. Plus de lignes ne garantit pas davantage d'exemples indépendants ni une amélioration de l'erreur ; le rapport conserve aussi les dégradations observées.

## Trois datasets réels, quatre tâches

Les deux notebooks actifs intègrent désormais Sentinel-2 2021–2025, Olive Tree Drought Stress (Fès, DOI 10.17632/22j26tpk63.1) et les mesures terrain OLEA-PRED (DOI 10.5281/zenodo.10920137). Les tâches restent séparées : prévision NDVI, prévision SPAD, classification du régime d'irrigation et relation SPAD–rendement.

| Source / tâche | Train | Validation | Test | Unités réservées |
|---|---:|---:|---:|---:|
| Sentinel-2 : prochain NDVI | 8 507 | 1 341 | 1 340 | 338 |
| Fès : prochain SPAD | 704 | 64 | 64 | 16 |
| Fès : régime 0/25/50/100 % | 704 | 64 | 64 | 16 |
| OLEA-PRED : rendement en kg | 37 | 8 | 8 | 24 (verger FBS) |

Ces nombres sont des exemples préparés, pas des observations indépendantes. Fès : 1 520 mesures, 80 arbres et 19 campagnes ; deux semaines d'entrée, pas de remplissage. Le test sur arbres réservés ne compte qu'une campagne et reste très petit. OLEA-PRED : 99 arbres au total, 77 rendements numériques utilisables, dont 53 à Settat et 24 à FBS ; les 22 valeurs « x » ne deviennent pas des zéros. La tâche OLEA-PRED utilise une séparation transversale par arbres, **pas une chronologie inventée**. LSTM/GRU/CNN-LSTM y sont non applicables.

Les fichiers terrain, sol et géométries sont récupérés et vérifiés ; les grosses archives images/EO ne sont pas importées par ce protocole tabulaire. Aucun appariement satellite–terrain entre sources n'est inventé. Les mesures SPAD et le régime d'irrigation ne sont pas des labels certifiés de stress. Les scores de cibles différentes ne sont pas classés directement entre eux.

Pour restaurer les sources : `../../.venv/Scripts/python.exe tools/import_benchmark_sources.py`. Pour préparer la suite depuis les entrées Sentinel déjà générées : `../../.venv/Scripts/python.exe tools/prepare_multidataset_benchmark.py`. Les données communes sont dans `data/processed/multidataset/`, avec `source_audit.json` et `suite_manifest.json`. Le notebook 01 exécute aussi cette préparation et vérifie les empreintes des téléchargements.

Exécuter les deux notebooks depuis `ai/research/` ou la racine du monorepo, avec le kernel `.venv/Scripts/python.exe` situé à la racine du monorepo.

1. **01_nettoyage_pretraitement.ipynb** : préparation du satellite puis des deux sources terrain, contrôles et export commun. Sorties satellite dédiées : `data/processed/model_inputs_sentinel/` ; suite complète : `data/processed/multidataset/`.
2. **02_entrainement_resultats.ipynb** : trois familles ML, trois DL sur les tâches temporelles, baseline adaptée à chaque tâche. `TASKS` sélectionne les quatre tâches ; `RUN_TRAINING=False` vérifie les entrées sans entraîner. Passer à `True` pour une nouvelle comparaison ; nom horodaté `multisource_...`.

DL : budgets de 50/100/150 époques, Early Stopping, deux configurations par budget. ML : trois configurations par famille. Normalisation sur train uniquement, sélection sur validation uniquement, test temporel et spatial séparés. Sorties : `outputs/benchmarks/<RUN_NAME>/` (modèles, métriques, prédictions, temps, graphiques et rapport HTML).

Les données ne contiennent pas de labels de stress : la tâche est une régression NDVI avec MAE, RMSE et R², pas une classification agronomique. Les lacunes de 2022 restent explicites ; aucune interpolation. La stabilité de la culture sur les cinq années n'est pas confirmée. Des groupes spatiaux distincts ne prouvent pas l'indépendance des exploitations. Les proportions d'exemples après filtrage diffèrent des proportions des mois.

Les jeux complémentaires ont été réintroduits à la demande de l'utilisateur. L'expérience Sentinel-2 `sentinel_2021_2025_20261103_140650` reste conservée ; ne pas l'écraser. Les nouveaux rapports indiquent explicitement les matrices/ROC des régimes Fès et les métriques de régression des autres tâches.

Première comparaison terrain réalisée : `outputs/benchmarks/multisource_fields_20261205/rapport.html`. Elle comprend 63 essais (27 SPAD, 27 régimes et 9 rendement), 120 lignes de métriques et 60 fichiers de prédictions de test vérifiés. Les résultats Sentinel historiques ne sont pas réentraînés dans cette expérience terrain. Les R² SPAD des modèles retenus sont négatifs et le transfert de rendement Settat vers FBS est mauvais : ne pas présenter l'ajout des sources comme une amélioration garantie ou un diagnostic validé.

Vérification des nouveaux résultats : `../../.venv/Scripts/python.exe tools/verify_multisource_results.py`. Une réinstallation standard de SciPy 1.18.1 a été nécessaire pour résoudre un chargement DLL bloqué pendant cette intégration ; les protections Windows n'ont pas été modifiées.

```powershell
.venv/Scripts/python.exe -m pip install -r requirements.txt
../../.venv/Scripts/python.exe tools/execute_pipeline_notebooks.py
../../.venv/Scripts/python.exe tools/test_notebook_handoff.py
```

Pour reconstruire les notebooks actuels (réinitialise leurs sorties) : `tools/build_current_satellite_notebooks.py`. L'ancien nom `tools/build_pipeline_notebooks.py` redirige vers ce générateur.
