"""Add field tasks to the two documented notebooks, preserving satellite preparation."""
from pathlib import Path
import nbformat as nb

ROOT=Path(__file__).resolve().parents[1]

def extend(book,name):
    if book.metadata.get('olivesmart_multisource'):return book
    md=nb.v4.new_markdown_cell
    code=nb.v4.new_code_cell
    if name.startswith('01'):
        book.cells[0].source='# 01 — Préparation multi-datasets OliveSmart\n\nTrois sources réelles : Sentinel-2 2021–2025, Drought Stress (Fès) et OLEA-PRED. Les étapes 1 à 9 préparent le satellite ; les étapes suivantes préparent les mesures terrain et un manifeste commun. Les données ne sont pas fusionnées sans correspondance entre parcelles, arbres et dates.'
        book.cells[-1].source='La préparation Sentinel-2 est terminée. Continuer avec les étapes suivantes pour créer les quatre tâches utilisées par 02.'
        source=(ROOT/'tools/prepare_multidataset_benchmark.py').read_text(encoding='utf-8')
        source=source.replace("ROOT = Path(__file__).resolve().parents[1]","ROOT = Path.cwd()")
        source=source.replace("if __name__=='__main__':\n    main()",'')
        # Split definitions from execution for readable, inspectable code.
        definitions,body=source.split('def main():',1)
        book.cells.extend([
            md('''## 10. Sources terrain et import reproductible

**But :** compléter le satellite par des mesures physiologiques et de rendement réelles.

- **Fès, DOI 10.17632/22j26tpk63.1** : Growth.xlsx, 1 520 lignes / 80 arbres / 19 campagnes. Les groupes reçoivent 0/25/50/100 % du besoin en eau. Cette variable décrit le traitement expérimental ; elle n'est pas une étiquette clinique de stress.
- **OLEA-PRED, DOI 10.5281/zenodo.10920137** : Field_DATA.rar et Shapefiles.rar. SPAD, rendement, sol et géométries sont conservés avec les fichiers originaux. Les images RGB de Fès (environ 9 Go) et les grosses archives EO/UAV OLEA-PRED ne sont pas téléchargées par cet import tabulaire.

Les empreintes SHA-256/MD5 publiées sont vérifiées, ainsi que les chemins des archives avant extraction. Par défaut, les fichiers déjà récupérés sont utilisés. Activer le téléchargement uniquement pour restaurer une source manquante. **Résultat attendu :** mesures locales et provenance sous data/raw/benchmark/.
'''),
            code("RUN_DOWNLOAD=False\nif RUN_DOWNLOAD:\n    import subprocess, sys\n    subprocess.run([sys.executable, str(ROOT/'tools/import_benchmark_sources.py')], check=True)"),
            md('''## 11. Définir les contrôles, les séquences et les exports

**But :** créer le même format de contrat pour les tâches, avec des protocoles adaptés.

Les fonctions ci-dessous exportent X/y, unités, dates et empreintes. Pour les tâches temporelles, la frontière est commune à tous les arbres : 70/15/15 des campagnes avant filtrage. Les fenêtres restent entièrement dans leur bloc et les arbres réservés sont absents du train et de la validation. Les timestamps réels sont aussi conservés. Aucun remplissage ni augmentation synthétique n'est appliqué. La normalisation reste réservée au train dans 02.
'''),code(definitions),
            md('''## 12. Préparer Fès et OLEA-PRED et conserver le satellite

**Fès :** agréger les dates par semaine de campagne, vérifier l'unicité arbre/semaine et réserver quatre arbres par régime. Les entrées sont hauteur, diamètre, couvert, SPAD moyen, température et branches. Les identifiants, le groupe et le régime d'irrigation sont exclus des prédicteurs. Les SPAD 1/2/3 ne sont pas utilisés comme substituts directs du SPAD moyen.

Deux campagnes d'entrée servent à prévoir le SPAD de la suivante ; pour la classification, la cible est son régime d'irrigation (0/25/50/100 %). **Limite :** 19 campagnes seulement, fenêtres courtes et très petit test sur les arbres réservés. Le DL est exploratoire et cette expérience ne valide pas un diagnostic de stress hydrique.

**OLEA-PRED :** utiliser le premier SPAD d'octobre, commun aux deux vergers, pour estimer le rendement en kg. Les valeurs « x » sont manquantes, jamais des zéros. Les arbres de Settat sont séparés en 70/15/15 de façon reproductible ; tous ceux de FBS constituent le test externe. Il s'agit d'une relation transversale, pas d'un split chronologique : la date précise de récolte n'est pas publiée dans ce tableau. Un seul prédicteur et de petits effectifs limitent fortement cette tâche. Les données du sol ne sont pas jointes sans correspondance documentée.

**Satellite :** recopier à l'identique les entrées six mois de 2021–2025 et vérifier leurs empreintes. **Résultat attendu :** quatre tâches distinctes, sans mélange de cibles ni modifications des résultats historiques.
'''),code('def main():'+body),code("main()\nsuite=json.loads((OUT/'suite_manifest.json').read_text(encoding='utf-8'))\ndisplay(pd.DataFrame([dict(tache=m['name'],type=m['kind'],**m['counts']) for m in suite]))\ndisplay(json.loads((OUT/'source_audit.json').read_text(encoding='utf-8')))"),
            md('''## 13. Passage au notebook 02

Les entrées communes sont dans **data/processed/multidataset/**. Sentinel-2 conserve aussi sa préparation dédiée. Exécuter 02 dans un kernel neuf. Les scores de NDVI, SPAD, kg et régime d'irrigation n'ont pas la même signification : comparer les modèles **au sein de chaque tâche**, avec leur baseline. OLEA-PRED ne fournit pas de séries suffisantes pour LSTM/GRU/CNN-LSTM ; leur résultat sera « non applicable », sans créer de séquences artificielles.
''')])
    else:
        book.cells[0].source='''# 02 — Comparaison multi-datasets OliveSmart

Exécuter 01 entièrement avant ce notebook. Quatre tâches indépendantes : prévision du NDVI (Sentinel-2), prévision du SPAD (Fès), régime d'irrigation expérimental (Fès) et estimation du rendement (OLEA-PRED).

Trois modèles ML + baseline sur chaque tâche ; LSTM, GRU, CNN-LSTM avec budgets 50/100/150 et Early Stopping sur les tâches temporelles. OLEA-PRED : modèles ML uniquement, séries répétées insuffisantes pour le DL. Métriques adaptées : MAE/RMSE/R² pour les régressions ; Accuracy, précision/rappel/F1 macro, confusion et ROC/AUC one-vs-rest pour les régimes. Ce régime n'est pas un diagnostic de stress hydrique.
'''
        for cell in book.cells:
            if cell.cell_type=='code':
                cell.source=cell.source.replace("RUN_NAME='sentinel_2021_2025_'","RUN_NAME='multisource_'")
                cell.source=cell.source.replace("parser.parse_args(['--run', RUN_NAME, '--tasks', 'sentinel_ndvi'])","parser.parse_args(['--run', RUN_NAME, '--tasks', *TASKS])")
                cell.source=cell.source.replace('data/processed/model_inputs_sentinel','data/processed/multidataset')
                if "RUN_NAME='multisource_'" in cell.source:
                    cell.source+="\nTASKS=['sentinel_ndvi','drought_spad','drought_irrigation','olea_yield']  # Sélection des tâches."
                if cell.source.startswith("prep=ROOT/"):
                    cell.source="""prep=ROOT/'data/processed/multidataset'
assert (prep/'suite_manifest.json').exists(), 'Exécuter 01 entièrement.'
suite=json.loads((prep/'suite_manifest.json').read_text(encoding='utf-8'))
assert set(TASKS).issubset({m['name'] for m in suite})
for manifest in suite:
    for f,h in manifest['files_sha256'].items():
        assert hashlib.sha256((prep/manifest['name']/f).read_bytes()).hexdigest()==h
    print(manifest['name'],manifest['kind'],manifest['counts'])
print('Entraînement demandé :',RUN_TRAINING)
if RUN_TRAINING:
    main()
else:
    print('Prêt : mettre RUN_TRAINING=True pour entraîner les tâches sélectionnées.')"""
                if cell.source.startswith('if RUN_TRAINING:'):
                    cell.source=cell.source.replace("(result/'sentinel_ndvi').glob('*learning.png')","result.glob('*/*learning.png')")
            else:
                cell.source=cell.source.replace('Aucun de leurs exemples','Aucun de leurs exemples')
        book.cells.insert(1,md('''## Lire les résultats selon la tâche

**Ne pas fusionner les tableaux en un classement universel.** Un RMSE de SPAD ne se compare pas à un RMSE de NDVI ou de kg. Le choix est effectué par RMSE de validation pour les régressions et F1 macro de validation pour la classification.

Sur Fès, les classes 0/1/2/3 correspondent à 0/25/50/100 % d'irrigation ; matrices de confusion et ROC utilisent ces labels réels de traitement. Les deux séries de SPAD sont courtes : les résultats DL sont exploratoires. Sur OLEA-PRED, la séparation est transversale par arbres et le test externe concerne un autre verger, sans chronologie suffisante. Les modèles DL y sont exclus et la baseline prédit la moyenne du rendement du train.

Les tests ne servent pas à régler les paramètres. La comparaison Sentinel-2 historique demeure dans son dossier initial ; les nouvelles expériences ont un nom multisource horodaté.
'''))
        # Generic single-source notes must remain accurate in the expanded version.
        for cell in book.cells:
            if cell.cell_type=='markdown':
                cell.source=cell.source.replace('Pour ce problème de régression, on minimise la RMSE de validation.','Pour les régressions, minimiser la RMSE de validation ; pour les régimes, maximiser le F1 macro de validation.')
                cell.source=cell.source.replace('mais elle n’est pas activée sur cette tâche sans labels.','et elle est activée sur les régimes d’irrigation de Fès, pas sur le NDVI.')
                cell.source=cell.source.replace('mais ne sont pas utilisées ici.','et sont utilisées sur les régimes d’irrigation à Fès.')
                cell.source=cell.source.replace('La sortie est un NDVI continu.','La sortie est continue pour la régression ou constituée de scores de classes pour la classification.')
                cell.source=cell.source.replace('Un modèle au meilleur état de validation','Un modèle au meilleur état de validation')
        # Replace single-dataset report conclusions with task-aware conclusions.
        for cell in book.cells:
            if cell.cell_type=='code' and cell.source.startswith('def main():'):
                start=cell.source.index("    body+=['<h2>Interprétation OliveSmart")
                end=cell.source.index("    (out/'rapport.html').write_text",start)
                cell.source=cell.source[:start]+"""    body+=['<h2>Interprétation scientifique</h2><p>Les modèles sont sélectionnés séparément pour chaque cible, baseline comprise. Les régimes d’irrigation ne constituent pas un diagnostic de stress. Sur OLEA-PRED, la relation SPAD-rendement est transversale, avec peu de données et un test sur un autre verger. Le DL est non applicable. Les séries courtes de Fès et une seule graine limitent la portée des conclusions. Aucun classement universel entre NDVI, SPAD et kg ne peut être établi.</p>']
"""+cell.source[end:]
    book.metadata['olivesmart_multisource']=True
    return book
