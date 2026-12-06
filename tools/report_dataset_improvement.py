"""Measured dataset gains and retrospective model-reliability report."""
from pathlib import Path
import json,html
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/dataset_improvement'
def main():
    verified=json.loads((OUT/'verification_v2.json').read_text(encoding='utf-8'))
    old=pd.read_csv(ROOT/'data/processed/sentinel_history_2021_2025/monthly_history.csv')
    new=pd.read_csv(ROOT/'data/processed/sentinel_enriched_2020_2025/monthly_history.csv')
    before=old.groupby(old.month.str[:4]).accepted.sum().rename('old_valid')
    after=new.groupby(new.month.str[:4]).accepted.sum().rename('new_valid')
    coverage=pd.concat([before,after],axis=1).fillna(0).astype(int).sort_index()
    coverage['added']=coverage.new_valid-coverage.old_valid
    coverage.to_csv(OUT/'coverage_gains.csv')
    # Review flags are not labels or automatic exclusions: changes may be agronomic or climatic.
    historical=new[new.accepted].assign(year=lambda f:f.month.str[:4]).groupby(['parcel_id','region','year']).ndvi.median().unstack('year')
    historical['median_shift_2020_2024']=historical.get('2024')-historical.get('2020')
    historical['review_large_shift']=historical.median_shift_2020_2024.abs()>.25
    historical.reset_index().to_csv(OUT/'historical_crop_review_flags.csv',index=False)
    fig,ax=plt.subplots(figsize=(9,3.5))
    coverage[['old_valid','new_valid']].plot.bar(ax=ax,color=['#9cae9d','#216749'])
    ax.set(title='Mesures réelles valides avant / après enrichissement',xlabel='Année',ylabel='Observations parcelle-mois')
    ax.legend(['Référence','Version enrichie']);fig.tight_layout();fig.savefig(OUT/'coverage_gains.png',dpi=160);plt.close(fig)
    rows=[]
    for suite in verified['suites']:
        row=dict(source=suite['source'],fold=suite['fold'],**suite['counts'])
        row['test_months']=', '.join(suite['target_months']['test'])
        rows.append(row)
    samples=pd.DataFrame(rows)
    samples.to_csv(OUT/'prepared_sample_gains.csv',index=False)
    def table(df):return df.to_html(index=False,float_format=lambda x:f'{x:.5f}',border=0)
    body=['<h1>OliveSmart : données satellitaires renforcées</h1>',
        f'<p><b>{verified["valid"]:,} observations valides</b>, dont <b>{verified["added"]:,} nouvelles mesures réelles</b>. '
        f'Les {verified["old_observations_preserved"]:,} mesures valides de référence sont conservées. Historique 2020–2025 ; pas de lignes synthétiques.</p>',
        '<h2>1. Couverture</h2>',table(coverage.reset_index().rename(columns={'month':'year'})),
        '<img src="coverage_gains.png" alt="Couverture avant après">',
        '<p>2020 ajoute un cycle annuel. Les lacunes de 2022 sont recherchées dans un autre accès Sentinel-2 L2A. '
        'Seuls des pixels réels passent les contrôles SCL, surface et réflectance. Les offsets Planetary Computer sont lus dans le XML de chaque produit, '
        'pas supposés à partir d’une date ; les produits C1 utilisent leur calibration STAC.</p>',
        '<h2>2. Calibration et traçabilité</h2>',
        f'<p>Contrôle sur {verified["source_calibration"]["pairs"]} paires parcelle-date : écart NDVI absolu moyen '
        f'{verified["source_calibration"]["mae"]:.5f}, 95e percentile {verified["source_calibration"]["p95"]:.5f}. '
        'Ce contrôle mesure la cohérence de traitement et non la santé des oliviers. Les empreintes des découpes, '
        'des XML et du CSV ont été vérifiées. Aucun jeton signé de téléchargement n’est enregistré dans la provenance.</p>',
        '<h2>3. Séquences et groupes spatiaux</h2>',table(samples),
        '<p>Six mois complets observés précèdent chaque cible. Le split dépend de la date cible. '
        'Les observations passées déjà disponibles peuvent servir de contexte au-delà d’une frontière de split ; '
        'aucune cible future n’entre dans les caractéristiques. Les normalisations restent ajustées sur train uniquement. '
        'C’est une prévision glissante à un mois, pas une prévision ouverte de plusieurs mois. '
        'Les polygones reliés par une distance inférieure à 100 m restent dans le même groupe spatial ; '
        'ces groupes ne sont pas des exploitations certifiées indépendantes.</p>']
    if (OUT/'controlled_comparison.csv').exists():
        d=pd.read_csv(OUT/'controlled_comparison.csv')
        summary=pd.read_csv(OUT/'reliability_summary.csv')
        pivot=d.pivot(index=['fold','seed','split','model'],columns='source',values='rmse').reset_index()
        pivot['rmse_reduction_percent']=100*(1-pivot.enriched/pivot.original)
        pivot.to_csv(OUT/'rmse_gains_common_targets.csv',index=False)
        gains=pivot.groupby(['fold','split','model']).agg(original_rmse=('original','mean'),enriched_rmse=('enriched','mean'),
            gain_percent=('rmse_reduction_percent','mean')).reset_index()
        body+=['<h2>4. Effet mesuré sur les prévisions</h2>',
            '<p>Versions comparées sur les mêmes cibles, mêmes groupes spatiaux et mêmes frontières. '
            'Trois graines (42, 7, 21) sur le découpage final ; deux découpages historiques supplémentaires à graine 42. '
            'Budget d’audit DL fixé à 50 avec Early Stopping et deux configurations ; le notebook complet conserve 50/100/150. '
            'Choix des paramètres sur validation uniquement. Un gain positif signifie une réduction de RMSE ; un gain négatif une dégradation. '
            'Les scores ci-dessous sont des moyennes sur les graines disponibles, pas des preuves de supériorité statistique. '
            'Les MAE/RMSE sont comparées en unités NDVI physiques ; les pertes standardisées ne sont pas directement comparables entre versions lorsque la variance du train change.</p>',
            table(gains),'<h3>Dispersion entre graines</h3>',table(summary[summary.fold.eq('final')]),
            '<p>Ne pas choisir rétroactivement une variante sur ces tests. Les années déjà consultées restent des évaluations rétrospectives. '
            'Une baisse d’erreur n’est pas supposée simplement parce que le volume a augmenté ; les gains et dégradations sont conservés.</p>']
        if (OUT/'validation_selected_comparison.csv').exists():
            selected=pd.read_csv(OUT/'validation_selected_comparison.csv')
            selected_pair=selected.pivot(index=['fold','seed','split'],columns='source',values='rmse').reset_index()
            selected_pair['gain_percent']=100*(1-selected_pair.enriched/selected_pair.original)
            selected_summary=selected_pair.groupby(['fold','split']).agg(original_rmse=('original','mean'),
                enriched_rmse=('enriched','mean'),gain_percent=('gain_percent','mean')).reset_index()
            selected_summary.to_csv(OUT/'selected_pipeline_summary.csv',index=False)
            body+=['<h3>Bilan du pipeline sélectionné sur validation</h3>',table(selected_summary),
                '<p>Ce tableau inclut aussi les dégradations. L’ajout d’historiques modifie la distribution d’apprentissage : '
                'un gain sur 2025 n’implique pas un gain sur 2023 ou 2024. Les moyennes entre graines ne constituent pas les '
                'performances d’un ensemble de modèles. Ne pas agréger arbitrairement tous les découpages en un seul score.</p>',
                '<h3>Modèles réellement sélectionnés sur validation</h3>',table(selected)]
    active=ROOT/'outputs/benchmarks/sentinel_enriched_active_20261205'
    if (active/'verification.json').exists():
        scores=pd.read_csv(active/'comparison.csv')
        selected=pd.read_csv(active/'validation_selected_models.csv').iloc[0].selected_model
        body+=['<h2>Profil actif 70/15/15 et entraînement complet</h2>',
            '<p>50 mois train (janvier 2020–février 2024), 11 validation (mars 2024–janvier 2025), '
            '11 test (février–décembre 2025). Six familles et baseline, budgets DL 50/100/150, Early Stopping. '
            'Les métriques ont été recalculées depuis les prédictions sauvegardées. Ce profil ne se compare pas directement '
            'aux scores du premier test de trois mois : dates, contexte et groupes spatiaux diffèrent.</p>',
            f'<p>Modèle sélectionné sur validation : <b>{html.escape(selected)}</b>. '
            'Ce choix concerne cette expérience rétrospective, pas une certification de généralisation future.</p>',
            table(scores[scores.split.isin(['test','independent'])][['model','split','n','mae','rmse','r2']]),
            '<p>Modèles et transformations : outputs/benchmarks/sentinel_enriched_active_20261205/.</p>']
    body+=['<h2>5. Limites</h2>',
        '<p>La culture est attestée aux visites, pas continuellement entre 2020 et 2025. '
        'L’ajout de 2020 exige une vérification de stabilité des plantations avant interprétation agronomique. '
        'Les régions sont déséquilibrées ; les parcelles et fenêtres restent corrélées. '
        'Plus de mesures ne signifie pas autant d’expériences indépendantes. Aucun label de stress hydrique n’est créé. '
        'Drought Stress et OLEA-PRED restent des expériences distinctes, sans jointure artificielle.</p>',
        f'<p>{int(historical.review_large_shift.sum())} polygones présentent un écart absolu de médiane annuelle NDVI supérieur à 0,25 entre 2020 et 2024. '
        'Ils sont signalés pour examen humain dans historical_crop_review_flags.csv, sans exclusion automatique ni diagnostic de changement de culture. '
        'La météo, la gestion, les plantations et la qualité du produit peuvent aussi expliquer ces écarts.</p>',
        '<h2>6. Reproduction</h2><pre>.venv/Scripts/python.exe tools/enrich_satellite_dataset.py --workers 8\n'
        '.venv/Scripts/python.exe tools/prepare_improved_satellite.py\n'
        '.venv/Scripts/python.exe tools/verify_improved_satellite.py\n'
        '.venv/Scripts/python.exe tools/benchmark_satellite_improvement.py\n'
        '.venv/Scripts/python.exe tools/report_dataset_improvement.py</pre>',
        '<p>Sources : <a href="https://doi.org/10.6084/m9.figshare.28486022.v2">polygones terrain marocains</a> ; '
        '<a href="https://github.com/Element84/earth-search/blob/main/docs/collections/sentinel-2-l2a.md">Earth Search Sentinel-2</a> ; '
        '<a href="https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a">Planetary Computer Sentinel-2 L2A</a>.</p>']
    (OUT/'rapport.html').write_text('<!doctype html><html lang="fr"><meta charset="utf-8"><title>OliveSmart - amélioration dataset</title>'
        '<style>body{font:15px system-ui;max-width:1400px;margin:30px auto;padding:20px;color:#173b2b}table{border-collapse:collapse;font-size:12px}td,th{padding:6px;border-bottom:1px solid #ccd}img{max-width:100%}h2{margin-top:40px}pre{background:#eef3ee;padding:15px}</style>'
        +''.join(body)+'</html>',encoding='utf-8')
    print(coverage.to_string())
    print(OUT/'rapport.html')

if __name__=='__main__':main()
