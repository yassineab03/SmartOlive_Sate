"""French scientific report from recorded satellite experiment; no model retraining."""
from pathlib import Path
import json,hashlib,html
import pandas as pd
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,Image
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'outputs/benchmarks/sentinel_2021_2025_20261103_140650'
FIG=ROOT/'tmp/pdfs/satellite_140650'
DEST=ROOT/'output/pdf';DEST.mkdir(parents=True,exist_ok=True)
PDF=DEST/'OliveSmart_Rapport_Sentinel_2021_2025.pdf'
d=pd.read_csv(RUN/'comparison.csv');protocol=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'))
models=['Baseline','RandomForest','XGBoost','LightGBM','LSTM_50','GRU_50','CNN-LSTM_50']
names=['Persistance','Random Forest','XGBoost','LightGBM','LSTM','GRU','CNN-LSTM']
font='Helvetica';bold='Helvetica-Bold'
if Path('C:/Windows/Fonts/arial.ttf').exists():
    pdfmetrics.registerFont(TTFont('Arial','C:/Windows/Fonts/arial.ttf'))
    pdfmetrics.registerFont(TTFont('ArialBold','C:/Windows/Fonts/arialbd.ttf'))
    pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='ArialBold',italic='Arial',boldItalic='ArialBold')
    font='Arial';bold='ArialBold'
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='BodyFR',fontName=font,fontSize=10,leading=14,spaceAfter=9,textColor=colors.HexColor('#243d33')))
styles.add(ParagraphStyle(name='SmallFR',parent=styles['BodyFR'],fontSize=8,leading=11,spaceAfter=6))
styles.add(ParagraphStyle(name='TitleFR',fontName=bold,fontSize=29,leading=35,textColor=colors.HexColor('#174c3b'),spaceAfter=20))
styles.add(ParagraphStyle(name='SectionFR',fontName=bold,fontSize=18,leading=23,textColor=colors.HexColor('#174c3b'),spaceAfter=16))
styles.add(ParagraphStyle(name='SubFR',fontName=bold,fontSize=12,leading=16,spaceBefore=9,spaceAfter=8,textColor=colors.HexColor('#174c3b')))
story=[]
def p(text,style='BodyFR'):story.append(Paragraph(text,styles[style]))
def h(text):p(text,'SubFR')
def page(title):
    if story:story.append(PageBreak())
    p(title,'SectionFR')
def image(path,w=475,h=None):
    im=Image(str(path));height=h or w*im.imageHeight/im.imageWidth
    story.append(Image(str(path),width=w,height=height));story.append(Spacer(1,7))
def table(headers,rows,widths=None):
    def cell(v,head=False):return Paragraph(html.escape(str(v)),ParagraphStyle(name='cell',fontName=bold if head else font,fontSize=8,leading=10,textColor=colors.white if head else colors.HexColor('#203b30')))
    values=[[cell(v,True) for v in headers]]+[[cell(v) for v in row] for row in rows]
    t=Table(values,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#225a46')),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.HexColor('#f0f5f1'),colors.white]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
    story.append(t);story.append(Spacer(1,10))
def fmt(x,n=4):return f'{x:.{n}f}'.replace('.',',')

p('OLIVESMART','SmallFR');story.append(Spacer(1,22))
p('Analyse satellitaire<br/>multi-temporelle<br/>des oliveraies','TitleFR')
p('Rapport expérimental : données, modèles et résultats','SubFR')
p('Historique Sentinel-2 2021-2025<br/>Expérience du 3 novembre 2026 à 14 h 06 : <b>sentinel_2021_2025_20261103_140650</b>')
story.append(Spacer(1,18))
table(['Périmètre','Valeur'],[['Observations satellitaires valides','27 657 sur 561 parcelles'],['Tâche évaluée','Prévision du NDVI du mois suivant à partir de six mois observés'],['Modèles','3 familles ML, 3 familles DL et une baseline de persistance'],['Évaluation','1 340 exemples temporels ; 338 exemples sur 113 parcelles réservées']],[150,325])
h('Résultat principal')
p('Les six modèles améliorent la RMSE des tests par rapport à la persistance. <b>CNN-LSTM est retenu par la validation</b>. GRU présente la meilleure RMSE temporelle observée (0,05913) et LSTM la meilleure RMSE spatiale observée (0,05122). Ces classements répondent à des critères différents.')
p('<b>Portée :</b> les résultats portent sur la prévision d’un indice de végétation. Aucun diagnostic de stress hydrique n’est validé par des labels terrain. Les matrices de confusion de ce rapport sont des descriptions par classes de NDVI, construites après la régression.','SmallFR')

page('1. But du projet et données réelles')
p('Le projet vise à exploiter la répétition des observations satellitaires pour suivre l’évolution des oliveraies, décrire leur saisonnalité et anticiper les variations de végétation. L’expérience étudiée compare des modèles capables de prévoir le prochain NDVI, afin d’identifier un compromis entre erreur, généralisation et coût de calcul.')
h('Importation et contrôle de qualité')
p('Les polygones d’oliveraies proviennent de la référence terrain marocaine publiée sous DOI 10.6084/m9.figshare.28486022.v2. Sur 563 polygones éligibles, 561 ont au moins une mesure valide. Les images Sentinel-2 Collection 1 L2A sont accessibles par le catalogue public Earth Search.')
p('Pour chaque parcelle-mois : scènes couvrant le polygone complet, nuages de scène au plus 40 %, puis jusqu’à deux candidats classés par nuages. Les bandes rouge B4 et proche infrarouge B8, à 10 m, sont calibrées avec les facteurs STAC. Le masque SCL 20 m est rééchantillonné au plus proche ; classes 4/5 retenues, au moins neuf pixels et 60 % localement valides. NDVI et SAVI sont calculés par pixel puis moyennés.')
p('<b>NDVI = (B8 - B4) / (B8 + B4).</b> Le SAVI utilise un facteur de correction du sol L = 0,5. Les mois rejetés restent manquants, sans interpolation. Les produits, dates, masques et empreintes SHA-256 sont conservés.')
image(ROOT/'outputs/sentinel_history_2021_2025/coverage.png',w=455)
p('Couverture presque complète hors 2022 ; environ 11,2 % des emplacements de 2022 sont exploitables. Une absence de mesure ne signifie pas une absence de végétation. La continuité de la culture avant/après la visite reste à vérifier.','SmallFR')

page('2. Protocole et modèles comparés')
table(['Bloc','Mois du calendrier','Cibles réellement évaluées','Exemples'],[['Train','01/2021 à 06/2024','07/2021 à 06/2024, avec lacunes','8 507'],['Validation','07/2024 à 03/2025','01/2025 à 03/2025','1 341'],['Test temporel','04/2025 à 12/2025','10/2025 à 12/2025','1 340'],['Test spatial','Mêmes dates que le test','10/2025 à 12/2025','338']],[82,128,197,68])
p('Le partage 70/15/15 concerne les 60 mois avant filtrage. Chaque exemple exige six mois d’entrée et le mois cible valides, entièrement dans un bloc. Les cibles des tests se limitent donc à octobre-décembre 2025. Ce ne sont pas neuf mois de cibles évaluées. Le test temporel concerne 447 parcelles ; le test spatial 113 parcelles absentes du train et de la validation.')
p('Environ 20 % des groupes spatiaux par région sont réservés. Les fortes superpositions de polygones restent dans un même groupe. Des groupes distincts ne garantissent pas des exploitations indépendantes. Entrées : NDVI, SAVI, rouge, proche infrarouge, sinus/cosinus du mois ; identifiants exclus. Normalisation des entrées et de la cible ajustée uniquement sur train.')
table(['Modèle','Principe et rôle'],[['Persistance','Prédit le dernier NDVI observé ; référence minimale à dépasser.'],['Random Forest','Moyenne de nombreux arbres sur les six mois aplatis.'],['XGBoost / LightGBM','Arbres boostés pour représenter des relations non linéaires.'],['LSTM','Réseau récurrent à mémoire pour résumer les séquences.'],['GRU','Réseau récurrent à portes, architecture plus compacte.'],['CNN-LSTM','Convolution temporelle puis mémoire LSTM.']],[120,355])
p('ML : trois configurations par famille, 150 arbres. DL : deux configurations par budget, plafonds 50/100/150, AdamW, Dropout 0,15, arrêt après 12 époques sans amélioration suffisante. Une graine (42), 27 essais au total. Les paramètres sont choisis sur validation ; aucun test ne sert à l’optimisation.','SmallFR')

page('3. Comparaison des performances')
p('<b>MAE</b> : erreur absolue moyenne. <b>RMSE</b> : pénalise davantage les grosses erreurs. Plus faibles = mieux, en unités NDVI. <b>R²</b> : qualité relative à une prédiction moyenne ; plus élevé = mieux. Un R² de 0,883 ne représente pas une accuracy de 88,3 %.')
for split,title in [('test','Test temporel - 1 340 exemples'),('independent','Test spatial - 338 exemples')]:
    h(title);v=d[d.split.eq(split)].set_index('model')
    table(['Modèle','MAE','RMSE','R²'],[[name,fmt(v.loc[m].mae),fmt(v.loc[m].rmse),fmt(v.loc[m].r2,3)] for m,name in zip(models,names)],[175,100,100,100])
p('<b>Gains sur la persistance :</b> GRU réduit la RMSE temporelle de 22,2 % ; LSTM réduit la RMSE spatiale de 28,1 %. CNN-LSTM réduit ces erreurs de 16,6 % et 24,9 %. Tous les modèles testés dépassent ici la baseline sur les tests.')
p('<b>Sélection conforme au protocole :</b> CNN-LSTM obtient la meilleure RMSE de validation (0,08227), devant LSTM (0,08299) et la persistance (0,08349). Son avantage de validation face à la baseline est faible, environ 1,5 %. GRU est meilleur sur le test temporel, mais le choisir rétroactivement sur ce test transformerait ce dernier en jeu de sélection.','SmallFR')

page('4. Époques, coûts et surapprentissage')
table(['Famille DL','Meilleure époque','Époques exécutées (50 / 100 / 150)'],[['LSTM','27','39 / 39 / 39'],['GRU','10','22 / 22 / 22'],['CNN-LSTM','44','50 / 56 / 56']],[125,120,230])
p('Les variantes 50/100/150 restituent le même état retenu pour chaque famille. Les plafonds ne sont pas des durées imposées : l’Early Stopping arrête plus tôt. Monter jusqu’à 100 ou 150 ne produit aucun gain dans ces essais ; cela ne prouve pas qu’un autre réglage ne pourrait jamais progresser.')
image(FIG/'learning.png',w=475)
p('Le train continue de s’améliorer tandis que la validation fluctue. Pour CNN-LSTM : RMSE train 0,04610 contre validation 0,08227 ; pour Random Forest : 0,03822 contre 0,08600. Ces écarts suggèrent surapprentissage et/ou changement de distribution. La saison de validation diffère de celle du test ; on ne peut pas attribuer tout l’écart au seul surapprentissage.','SmallFR')
v=d[d.split.eq('test')].set_index('model')
table(['Modèle','Essai retenu (s)','Recherche (s)','Inférence (ms/exemple)'],[[name,fmt(v.loc[m].fit_seconds,3),fmt(v.loc[m].search_seconds,2),fmt(v.loc[m].inference_ms_per_sample,5)] for m,name in zip(models[1:],names[1:])],[155,95,95,130])
p('Temps CPU sur la machine de l’expérience, deux threads. Valeurs DL : variante plafond 50. La recherche inclut les configurations du budget concerné, pas l’ensemble des trois budgets. Inférence : médiane de cinq passages sur le lot test, hors prétraitement. La persistance est une lecture de tableau, son temps quasi nul n’est pas comparable à un service complet.','SmallFR')

page('5. Lecture des prédictions')
p('Les graphiques suivants concernent CNN-LSTM_50, modèle retenu par validation. À gauche, la diagonale correspond à une prévision exacte. Les écarts verticaux sont les erreurs. À droite, les premiers exemples sont ordonnés par parcelle puis date : la ligne ne représente pas une seule parcelle suivie en continu.')
image(RUN/'sentinel_ndvi/CNN-LSTM_50_test.png',w=475)
image(RUN/'sentinel_ndvi/CNN-LSTM_50_independent.png',w=475)
h('Interprétation')
p('Les prédictions suivent globalement les niveaux observés. Les valeurs élevées présentent davantage de dispersion et une tendance visible au lissage. Une RMSE moyenne satisfaisante n’exclut pas des erreurs importantes pour certaines observations. Examiner les erreurs par niveau de NDVI, région et parcelle avant une utilisation opérationnelle.')
p('Les meilleurs scores spatiaux ne prouvent pas que le transfert est intrinsèquement plus facile : le test spatial ne comporte que 338 exemples et sa distribution diffère du test temporel. Les 113 parcelles ne représentent pas autant de saisons indépendantes.','SmallFR')

page('6. Matrices de confusion descriptives')
p('<b>Attention : la tâche entraînée est une régression.</b> Une matrice de confusion exige des classes. Nous transformons ici, après prédiction, le NDVI observé et prédit en trois intervalles : <b>NDVI &lt; 0,30 ; 0,30 ≤ NDVI &lt; 0,60 ; NDVI ≥ 0,60</b>. Ces seuils illustratifs n’ont pas servi à entraîner ou sélectionner les modèles et ne sont pas des seuils agronomiques validés de stress.')
imgs=Table([[Image(str(FIG/'confusion_test.png'),width=237,height=174),Image(str(FIG/'confusion_independent.png'),width=237,height=174)]],colWidths=[237,238])
story.append(imgs);story.append(Spacer(1,8))
p('Lignes : classes observées ; colonnes : classes prédites. La diagonale compte les observations dans le même intervalle. Les autres cellules mesurent les franchissements de seuil. Une petite erreur autour de 0,30 peut changer la classe, alors qu’une erreur plus grande dans le même intervalle ne change pas la classe.','SmallFR')
c=pd.read_csv(FIG/'ndvi_bin_metrics.csv')
table(['Modèle','Accuracy temp.','F1 macro temp.','Accuracy spatial','F1 macro spatial'],[[name,fmt(c[(c.model==m)&(c.split=='test')].accuracy.iloc[0],3),fmt(c[(c.model==m)&(c.split=='test')].f1_macro.iloc[0],3),fmt(c[(c.model==m)&(c.split=='independent')].accuracy.iloc[0],3),fmt(c[(c.model==m)&(c.split=='independent')].f1_macro.iloc[0],3)] for m,name in zip(models,names)],[131,86,86,86,86])
p('Pour CNN-LSTM, précision/rappel/F1 macro : temporel <b>0,900 / 0,791 / 0,823</b> ; spatial <b>0,864 / 0,789 / 0,814</b>. Le F1 macro donne le même poids aux trois classes. Ces scores dépendent des seuils et de la distribution des niveaux de NDVI. Ils ne doivent pas être présentés comme une précision de détection du stress hydrique. Aucune ROC de stress n’est justifiée par ces données.')

page('7. Conclusion scientifique et perspectives')
h('Ce que les résultats établissent')
p('Sur les données et dates évaluées, les modèles apprennent une information utile pour prévoir le NDVI au-delà de la persistance. Les réseaux récurrents sont compétitifs face aux modèles à arbres. La convolution supplémentaire de CNN-LSTM n’améliore pas uniformément les tests : une architecture plus complexe n’est pas automatiquement meilleure.')
h('Quel modèle retenir pour OliveSmart ?')
p('<b>Pour cette expérience, conserver CNN-LSTM comme modèle sélectionné par le protocole de validation.</b> GRU et LSTM sont les meilleurs candidats observés respectivement sur les tests temporel et spatial. Avant un choix de déploiement, confirmer leur comportement dans un nouveau protocole défini à l’avance, sans réutiliser les tests déjà consultés comme évaluation finale indépendante.')
h('Limites à mentionner dans le mémoire')
for text in ['Les cibles de test ne couvrent que trois mois de 2025 ; les exemples glissants et les parcelles voisines sont corrélés.', 'Une seule graine et une petite grille d’hyperparamètres : les écarts proches entre modèles ne démontrent pas une supériorité statistique.', 'Lacunes importantes en 2022 ; culture attestée à la visite seulement ; continuité et limites d’exploitation inconnues.', 'Échantillon régional déséquilibré, majoritairement El Haouz ; absence de labels terrain de stress associés aux acquisitions.']:
    p('• '+text)
h('Travaux prioritaires')
p('Définir une validation chronologique glissante sur plusieurs saisons, répéter plusieurs graines, examiner les erreurs par région et groupe spatial, puis réserver un nouveau test final. Ajouter des intervalles d’incertitude respectant la corrélation spatiale/temporelle. Pour diagnostiquer le stress hydrique, collecter des mesures terrain sur les mêmes parcelles et dates.')
h('Sources et traçabilité')
p('Données terrain : <link href="https://doi.org/10.6084/m9.figshare.28486022.v2" color="#225a46">doi.org/10.6084/m9.figshare.28486022.v2</link>.<br/>Images : Sentinel-2 C1 L2A, catalogue Earth Search.<br/>Résultats : dossier sentinel_2021_2025_20261103_140650 ; comparison.csv, protocol.json, hyperparameter_trials.csv, historiques et prédictions sauvegardées. Le rapport ne réentraîne aucun modèle.','SmallFR')
p('Reproductibilité : graine 42 ; Python '+protocol['python']+' ; PyTorch '+protocol['versions']['torch']+' ; scikit-learn '+protocol['versions']['scikit-learn']+'. Les matrices par intervalles sont recalculées à partir des prédictions enregistrées.','SmallFR')

def footer(canvas,doc):
    canvas.saveState();canvas.setStrokeColor(colors.HexColor('#c4d3c9'));canvas.line(50,43,545,43)
    canvas.setFont(font,8);canvas.setFillColor(colors.HexColor('#486154'))
    canvas.drawString(50,29,'OliveSmart | Expérience 20261103_140650 | 3 novembre 2026')
    canvas.drawRightString(545,29,str(doc.page));canvas.restoreState()
doc=SimpleDocTemplate(str(PDF),pagesize=A4,rightMargin=50,leftMargin=50,topMargin=48,bottomMargin=58,title='OliveSmart - Analyse satellitaire et comparaison des modèles',author='Projet OliveSmart')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
reader=PdfReader(PDF)
assert len(reader.pages)==8,f'Unexpected pagination: {len(reader.pages)}'
assert all(len(p.extract_text())>150 for p in reader.pages)
audit=dict(pdf=str(PDF),pages=len(reader.pages),source_sha256={f:hashlib.sha256((RUN/f).read_bytes()).hexdigest() for f in ['comparison.csv','protocol.json','hyperparameter_trials.csv']},ndvi_class_thresholds=[.3,.6],classification_note='Descriptive NDVI bins, not stress labels')
(FIG/'report_audit.json').write_text(json.dumps(audit,indent=2,ensure_ascii=False),encoding='utf-8')
print(PDF);print('Pages:',len(reader.pages))
