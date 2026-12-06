"""Activate the verified improved task in the common suite, never overwrite baseline inputs."""
from pathlib import Path
import json,hashlib,shutil
import nbformat as nb
ROOT=Path(__file__).resolve().parents[1]

def activate():
    report=json.loads((ROOT/'outputs/dataset_improvement/verification_v2.json').read_text(encoding='utf-8'))
    assert report['status']=='verified'
    data=ROOT/'data/processed/sentinel_enriched_2020_2025'
    status=json.loads((data/'status.json').read_text(encoding='utf-8'))
    assert status['complete'] and not status['errors']
    assert report['dataset_sha256']==hashlib.sha256((data/'monthly_history.csv').read_bytes()).hexdigest()
    common=ROOT/'data/processed/multidataset'
    source=ROOT/'data/processed/satellite_reliability_v2/enriched/final_70_15_15/sentinel_ndvi'
    m=json.loads((source/'manifest.json').read_text(encoding='utf-8'))
    for file,checksum in m['files_sha256'].items():
        assert hashlib.sha256((source/file).read_bytes()).hexdigest()==checksum
        shutil.copy2(source/file,common/'sentinel_ndvi'/file)
    shutil.copy2(source/'manifest.json',common/'sentinel_ndvi/manifest.json')
    suite=json.loads((common/'suite_manifest.json').read_text(encoding='utf-8'))
    suite=[m if x['name']=='sentinel_ndvi' else x for x in suite]
    (common/'suite_manifest.json').write_text(json.dumps(suite,indent=2,ensure_ascii=False),encoding='utf-8')
    print('Active satellite task:',m['counts'],'; other datasets unchanged.')

def explain(book,name):
    # The old workflow remains reproducible until the enriched version is verified.
    if not (ROOT/'outputs/dataset_improvement/verification_v2.json').exists():return book
    if book.metadata.get('satellite_reliability_v2'):return book
    md=nb.v4.new_markdown_cell;code=nb.v4.new_code_cell
    if name.startswith('01'):
        book.cells[0].source+='\n\n**Version satellite améliorée 2020–2025 :** les premières étapes reconstruisent la référence conservée. Les étapes finales construisent et activent le nouvel historique ; ce sont leurs sorties qui seront chargées par 02. Les datasets terrain restent distincts.'
        source=(ROOT/'tools/prepare_improved_satellite.py').read_text(encoding='utf-8')
        source=source.replace("ROOT=Path(__file__).resolve().parents[1]","ROOT=Path.cwd()")
        source=source.replace("args=ap.parse_args()","args=ap.parse_args([])")
        source=source.replace("if __name__=='__main__':main()",'')
        book.cells.extend([md('''## 14. Exploiter l’historique amélioré sans fuite temporelle

**But :** récupérer les observations réelles manquantes de 2022 et ajouter le cycle annuel 2020, sans fabriquer de mesures. L'ancien CSV reste une référence immuable. Les acquisitions Planetary Computer utilisent les offsets et la quantification du XML de chaque produit ; un contrôle sur les mêmes parcelles et dates vérifie leur cohérence avec la référence C1.

**Séquences causales :** six mois observés pour prévoir le suivant, sans interpolation. Le split dépend de la date de la cible. Une prévision de juillet peut utiliser les observations de janvier à juin, même si juin était dans le bloc précédent : ces observations étaient déjà disponibles. Les transformations et l'apprentissage restent ajustés exclusivement sur le train. C'est une prévision glissante à un mois avec nouvelles observations au fil du temps, pas une prévision ouverte de neuf mois sans nouvelle donnée.

**Test spatial renforcé :** tous les polygones situés à moins de 100 m sont reliés en groupes ; aucun voisin à moins de 100 m ne traverse la frontière train/test spatial. Cela ne prouve pas une indépendance par exploitation. Les réservations sont identiques dans les comparaisons version originale/améliorée.

**Évaluation active :** 70/15/15 des 72 mois arrondis à 50/11/11 mois : train janvier 2020–février 2024, validation mars 2024–janvier 2025, test février–décembre 2025. Jusqu'à onze mois de cibles de test sont évaluables si le contexte est observé. L'audit avant/après conserve en parallèle les anciennes frontières pour isoler l'effet de l'enrichissement, et deux découpages historiques supplémentaires couvrent 2023 et 2024. Les dates 2025 ayant déjà été consultées, il s'agit d'une validation rétrospective, pas d'un nouveau test final vierge.

**Résultat attendu :** sept jeux préparés (original/amélioré × trois découpages d'audit et profil actif 70/15/15), exportés sous data/processed/satellite_reliability_v2/. Aucun seuil ou donnée synthétique n'est utilisé pour améliorer artificiellement les scores.
'''),code(source),code('main()'),md('''## 15. Activer les entrées satellite vérifiées dans la suite commune

**But :** synchroniser 01 et 02. Les empreintes de la nouvelle version doivent correspondre au rapport de vérification. Les entrées finales améliorées remplacent uniquement la tâche satellite du manifeste commun ; les entrées Drought Stress et OLEA-PRED sont conservées. La référence et ses anciens résultats restent accessibles. Réexécuter la vérification après toute nouvelle extraction.
'''),code("import sys\nif str(ROOT/'tools') not in sys.path:\n    sys.path.insert(0,str(ROOT/'tools'))\nfrom promote_satellite_reliability import activate\nactivate()")])
    else:
        book.cells[0].source+='\n\n**Satellite v2 :** historique 2020–2025, séquences causales, contexte passé disponible à travers les frontières, groupes spatiaux séparés de 100 m. Les autres tâches gardent leurs protocoles propres. Exécuter 01 entièrement pour activer cette version.'
        book.cells.insert(1,md('''## Amélioration des données et validation de fiabilité

La nouvelle quantité de données n'est pas une preuve d'amélioration des prévisions. Le contrôle dédié compare les versions sur les mêmes dates et parcelles cibles, trois graines pour le découpage final et deux découpages historiques supplémentaires. Voir outputs/dataset_improvement/ pour les résultats. Les tests déjà consultés ne deviennent pas des tests finaux indépendants simplement parce que le dataset change.

La préparation active respecte 70/15/15 des mois avec arrondi 50/11/11. Elle utilise le passé observé causal, sans interpolation ni normalisation sur test. L'audit avant/après utilise séparément des frontières fixes pour comparer les sources ; il ne remplace pas la description du profil actif. Les fenêtres et dates effectives sont décrites par le manifeste.
'''))
    book.metadata['satellite_reliability_v2']=True
    return book

if __name__=='__main__':activate()
