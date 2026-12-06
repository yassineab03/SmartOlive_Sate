"""Pedagogical PDF: proposed OliveSmart architecture, not an implemented system."""
from pathlib import Path
import math
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, Rect, Line, Polygon, String

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/pdf/OliveSmart_Comprendre_Architecture_Microservices.pdf'
OUT.parent.mkdir(parents=True,exist_ok=True)
for name,file in [('Arial','arial.ttf'),('Arial-Bold','arialbd.ttf'),('Arial-Italic','ariali.ttf')]:
    pdfmetrics.registerFont(TTFont(name,str(Path('C:/Windows/Fonts')/file)))
pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='Arial-Bold',italic='Arial-Italic',boldItalic='Arial-Bold')
C=colors.HexColor
GREEN=C('#244F42');INK=C('#21352E');MUTED=C('#5E6C66');LIGHT=C('#EFF5F0');BLUE=C('#EAF1F8');PURPLE=C('#F0EBF7');AMBER=C('#FFF2D8')
W=505.27
styles={
 'body':ParagraphStyle('body',fontName='Arial',fontSize=10.1,leading=14.3,textColor=INK,spaceAfter=8),
 'small':ParagraphStyle('small',fontName='Arial',fontSize=8.4,leading=11.5,textColor=MUTED,spaceAfter=6),
 'h1':ParagraphStyle('h1',fontName='Arial-Bold',fontSize=23,leading=28,textColor=GREEN,spaceAfter=13),
 'h2':ParagraphStyle('h2',fontName='Arial-Bold',fontSize=12,leading=16,textColor=GREEN,spaceBefore=10,spaceAfter=6),
 'lead':ParagraphStyle('lead',fontName='Arial',fontSize=12.2,leading=18,textColor=GREEN,spaceAfter=15),
 'cell':ParagraphStyle('cell',fontName='Arial',fontSize=9,leading=12.2,textColor=INK),
 'th':ParagraphStyle('th',fontName='Arial-Bold',fontSize=9,leading=12,textColor=colors.white),
 'ref':ParagraphStyle('ref',fontName='Arial',fontSize=8.2,leading=11.4,textColor=INK,spaceAfter=8,splitLongWords=True),
}
story=[]
def p(text,style='body'):return Paragraph(text,styles[style])
def add(text,style='body'):story.append(p(text,style))
def h(text):add(text,'h2')
def bullet(title,text):add(f'<b>{title}</b> {text}')
def callout(title,text,bg=LIGHT):
    t=Table([[p(title,'h2')],[p(text)]],colWidths=[W-22]);t.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,-1),bg),('BOX',(0,0),(-1,-1),.6,C('#D4DED7')),
        ('LEFTPADDING',(0,0),(-1,-1),11),('RIGHTPADDING',(0,0),(-1,-1),11),
        ('TOPPADDING',(0,0),(-1,0),0),('BOTTOMPADDING',(0,-1),(-1,-1),7)]))
    story.extend([KeepTogether([t]),Spacer(1,10)])
def table(headers,rows,widths):
    data=[[p(escape(x),'th') for x in headers]]+[[p(x,'cell') for x in row] for row in rows]
    t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),GREEN),('VALIGN',(0,0),(-1,-1),'TOP'),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,C('#F4F7F4')]),
        ('LINEBELOW',(0,0),(-1,0),.6,GREEN),('LINEBELOW',(0,1),(-1,-1),.35,C('#DAE2DC')),
        ('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),
        ('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
    story.extend([t,Spacer(1,9)])
def chapter(num,title,intro):
    if story:story.append(PageBreak())
    add(f'OLIVESMART / NOTE DE CONCEPTION / {num:02d}','small')
    add(title,'h1');add(intro,'lead')
def box(d,x,y,w,h,title,sub='',fill=LIGHT):
    d.add(Rect(x,y,w,h,rx=5,ry=5,fillColor=fill,strokeColor=C('#AEBFB5'),strokeWidth=.7))
    lines=[(title,'Arial-Bold',9.3)]+[(t,'Arial',8) for t in sub.split('\n') if t]
    top=y+h/2+(len(lines)-1)*6
    for i,(text,font,size) in enumerate(lines):d.add(String(x+w/2,top-i*12,text,textAnchor='middle',fontName=font,fontSize=size,fillColor=INK))
def arrow(d,points,label=None,dashed=False,color=GREEN,labelpos=None):
    for a,b in zip(points,points[1:]):
        line=Line(*a,*b,strokeColor=color,strokeWidth=1)
        if dashed:line.strokeDashArray=[4,3]
        d.add(line)
    a,b=points[-2:];ang=math.atan2(b[1]-a[1],b[0]-a[0]);size=5
    pts=[b[0],b[1],b[0]-size*math.cos(ang-.5),b[1]-size*math.sin(ang-.5),b[0]-size*math.cos(ang+.5),b[1]-size*math.sin(ang+.5)]
    d.add(Polygon(pts,fillColor=color,strokeColor=color,strokeWidth=.5))
    if label:
        x,y=labelpos or ((a[0]+b[0])/2,(a[1]+b[1])/2+5)
        d.add(String(x,y,label,textAnchor='middle',fontName='Arial',fontSize=7.4,fillColor=MUTED))

def architecture():
    d=Drawing(W,395)
    box(d,180,340,145,43,'Interface web','Next.js / React',BLUE)
    box(d,0,270,145,48,'Identité','Keycloak / OIDC',AMBER)
    box(d,180,270,145,48,'API Gateway','Routage des API')
    box(d,0,185,205,55,'orchard-service','Parcelles / observations\nJava - Spring Boot')
    box(d,300,185,205,55,'analysis-service','Prévisions / jobs / signalements\nJava - Spring Boot')
    box(d,0,105,145,44,'Stockage parcelles','PostgreSQL / PostGIS',C('#F0F1F1'))
    box(d,360,105,145,44,'Stockage analyses','PostgreSQL',C('#F0F1F1'))
    box(d,180,55,150,55,'ai-inference-service','Inférence du modèle figé\nPython - FastAPI',PURPLE)
    box(d,180,0,150,34,'Artefacts versionnés','Poids + normalisateurs',C('#F0F1F1'))
    arrow(d,[(252,340),(252,318)],'API métier',labelpos=(291,330))
    arrow(d,[(145,294),(162,294),(162,362),(180,362)],'Connexion OIDC',labelpos=(91,350),dashed=True)
    arrow(d,[(252,270),(252,255),(102,255),(102,240)])
    arrow(d,[(252,270),(252,255),(402,255),(402,240)])
    arrow(d,[(300,210),(205,210)],'REST : historique',labelpos=(252,220))
    arrow(d,[(72,185),(72,149)])
    arrow(d,[(432,185),(432,149)])
    arrow(d,[(332,185),(332,164),(255,164),(255,110)],'REST : prévision',labelpos=(262,174))
    arrow(d,[(255,55),(255,34)])
    return d

def sequence():
    d=Drawing(W,306);xs=[39,125,211,297,383,469]
    names=[('Next.js','interface'),('Gateway','entrée API'),('Analysis','service'),('Orchard','service'),('FastAPI','modèle'),('Base','analyses')]
    for x,(a,b) in zip(xs,names):
        box(d,x-35,270,70,34,a,b,BLUE if x==39 else LIGHT)
        d.add(Line(x,270,x,8,strokeColor=C('#B9C7BE'),strokeWidth=.7,strokeDashArray=[3,3]))
    steps=[(0,1,'1. POST analyse',False),(1,2,'2. Route + identité',False),
        (2,3,'3. Lire 6 mois',False),(3,2,'4. Historique',True),
        (2,4,'5. Fenêtre 6 x 6',False),(4,2,'6. NDVI + version',True),
        (2,5,'7. Enregistrer résultat',False),(5,2,'8. Confirmation',True),
        (2,1,'9. Résultat',True),(1,0,'10. Afficher',True)]
    for i,(a,b,label,reply) in enumerate(steps):
        y=248-i*24
        arrow(d,[(xs[a],y),(xs[b],y)],label,dashed=reply,labelpos=((xs[a]+xs[b])/2,y+5))
    return d

def asynchronous():
    d=Drawing(W,192)
    box(d,0,133,145,49,'analysis-service','Crée et suit le job')
    box(d,184,133,136,49,'RabbitMQ','File de commandes',AMBER)
    box(d,359,133,146,49,'Worker analyse','Processus du même domaine')
    box(d,359,49,146,49,'FastAPI','Inférence en REST',PURPLE)
    box(d,0,49,145,49,'Base analyses','Jobs / résultats / progression',C('#F0F1F1'))
    arrow(d,[(145,158),(184,158)],dashed=True)
    arrow(d,[(320,158),(359,158)],dashed=True)
    arrow(d,[(432,133),(432,98)],'REST',labelpos=(458,112))
    arrow(d,[(359,136),(343,136),(343,74),(145,74)],'Sauvegarde dans sa base',labelpos=(246,83))
    arrow(d,[(72,133),(72,98)])
    d.add(String(252,17,'Le navigateur suit le job par GET /api/analyses/{id}.',textAnchor='middle',fontName='Arial',fontSize=9,fillColor=GREEN))
    return d

chapter(1,'Comprendre la proposition',
    'Transformer les résultats IA en une application utilisable, avec des responsabilités simples à expliquer et à tester.')
callout('Décision proposée',
    '<b>Next.js / React + deux services métier Spring Boot + un service d’inférence FastAPI.</b> '
    'Les parcelles et leurs observations appartiennent à orchard-service ; les prévisions, les demandes de calcul et les signalements appartiennent à analysis-service. '
    'Le modèle existant est réutilisé sans relancer son entraînement.')
h('Pourquoi ce rapport ?')
add('Il explique le raisonnement derrière l’architecture : quel problème résout chaque composant, comment une action utilisateur traverse le système, '
    'et quelles complications nous pouvons différer. Il constitue une <b>proposition de conception à discuter</b>, pas une description de services déjà déployés ni une validation du professeur.')
table(['État','Ce que cela signifie'],[
    ['<b>Confirmé par vous</b>','La partie IA est laissée en l’état. Le front-end sera en <b>Next.js / React</b>. Aucun nombre précis de services n’a été imposé dans les éléments transmis.'],
    ['<b>Disponible dans le projet</b>','Historique Sentinel-2 2020-2025 : <b>40 280 observations valides sur 561 parcelles</b>. Modèles entraînés, normalisateurs et résultats enregistrés. Le GRU est le candidat sélectionné par validation dans le protocole principal. [S2]'],
    ['<b>À construire</b>','API métier Spring Boot, exposition FastAPI, authentification, interface, bases applicatives et déploiement. Le registre MLflow et les files de traitement sont des intégrations proposées, pas des acquis.'],
], [116,W-116])
h('Comment lire les pages suivantes')
add('<b>Pages 2 à 4 :</b> comprendre le produit, le schéma global et la propriété des données.<br/>'
    '<b>Pages 5 à 7 :</b> suivre un calcul, comprendre l’asynchrone et les contrats d’API.<br/>'
    '<b>Pages 8 à 11 :</b> sécurité, limites scientifiques, étapes de réalisation et vocabulaire.')
add('Version du 6 décembre 2026. Les noms de services et d’API sont proposés ; ils pourront être ajustés avant le développement.','small')

chapter(2,'Partir de l’utilisateur',
    'Une architecture est utile si elle rend un parcours métier compréhensible. Nous partons donc des écrans et des actions attendues.')
table(['Acteur','Ce qu’il doit pouvoir faire'],[
    ['<b>Exploitant</b>','Consulter les parcelles auxquelles il a accès, leur historique, leurs prévisions et leurs signalements.'],
    ['<b>Technicien / agronome</b>','Suivre plusieurs exploitations autorisées, demander des analyses et examiner les écarts.'],
    ['<b>Administrateur</b>','Gérer les comptes, les affectations aux exploitations et la configuration du modèle servi.'],
], [135,W-135])
h('Les écrans d’une première version')
table(['Écran','Information présentée'],[
    ['Carte / tableau de bord','Polygones, date de dernière observation et état de disponibilité. Une parcelle sans données est distinguée d’une parcelle analysée sans signalement.'],
    ['Fiche parcelle','Historique NDVI, mois cible et valeur de la prévision, version du modèle et qualité des données.'],
    ['Mes analyses','Demandes en cours, résultats, traitements partiellement réussis et causes d’échec.'],
    ['Signalements','Écarts à examiner ; statut ouvert, pris en charge ou clôturé. Aucun diagnostic de stress n’est annoncé.'],
    ['Administration','Utilisateurs, droits d’accès et affectations aux exploitations.'],
], [135,W-135])
callout('Exemple de parcours',
    'Un exploitant se connecte, ouvre une parcelle, consulte son historique puis demande une prévision. '
    'L’application vérifie ses droits et les données disponibles, calcule le résultat et l’enregistre. '
    'L’utilisateur peut ensuite retrouver cette prévision sans recalculer à chaque ouverture de l’écran.')
h('Périmètre de démonstration')
add('Commencer avec les données existantes permet de montrer un parcours complet. Les comptes et affectations de démonstration devront être identifiés comme tels : '
    'le jeu de données scientifique ne fournit pas automatiquement un annuaire d’exploitants propriétaires. '
    'L’acquisition de nouvelles images et le suivi en temps réel constituent une évolution distincte.')

chapter(3,'Voir l’architecture d’ensemble',
    'Trois services applicatifs, une entrée commune et une identité centralisée. Les blocs représentent ici une proposition, pas l’état du déploiement.')
story.append(architecture());story.append(Spacer(1,8))
add('<b>Lecture :</b> Next.js appelle les API métier via la Gateway. La connexion OIDC passe par Keycloak. '
    'analysis-service demande l’historique à orchard-service, puis transmet les six mois de variables à FastAPI. '
    'Chaque service métier enregistre uniquement dans son propre stockage. Les flèches pleines montrent les appels ou accès ; les réponses REST sont omises.','small')
h('Pourquoi ces frontières ?')
bullet('Parcelles et observations :','leur cycle de vie dépend de la géométrie, des imports et de la qualité des acquisitions.')
bullet('Analyses et prévisions :','leur cycle de vie dépend des demandes, de la version du modèle, des résultats et des reprises.')
bullet('Inférence Python :','elle possède ses dépendances scientifiques et un déploiement distinct ; elle ne gère ni propriétaires ni droits métier.')
add('Le worker et RabbitMQ sont détaillés page 6 ; MLflow, la configuration et la supervision, page 8. '
    'Ces composants complètent les services métier.','small')

chapter(4,'Définir qui possède quoi',
    'La séparation devient réelle lorsque chaque donnée a un propriétaire et que les autres services passent par un contrat.')
table(['Service','Responsabilités et données propres','Interfaces principales'],[
    ['<b>orchard-service</b><br/>Spring Boot + JPA<br/>PostgreSQL / PostGIS',
     'Exploitations, parcelles et géométries ; affectations d’accès métier ; observations mensuelles, acquisitions et contrôles de qualité.',
     'Lire les parcelles ; importer / consulter les observations ; fournir un instantané d’historique autorisé.'],
    ['<b>analysis-service</b><br/>Spring Boot + JPA<br/>PostgreSQL',
     'Demandes de calcul, progression, prévisions datées, référence aux entrées utilisées, signalements et historique de traitement.',
     'Demander une analyse ; consulter une prévision ; suivre un job ; traiter un signalement.'],
    ['<b>ai-inference-service</b><br/>FastAPI + PyTorch<br/>Sans base métier',
     'Charger l’artefact choisi, contrôler la forme et l’ordre des variables, appliquer les normalisateurs et exécuter le modèle.',
     'POST /v1/forecast ; contrôles de santé et de disponibilité du modèle.'],
], [124,211,W-335])
h('Exemple de modèle de données')
add('<b>Dans orchard :</b> Exploitation 1 - N Parcelle ; Parcelle 1 - N ObservationMensuelle. '
    'Une observation porte notamment un mois, une date d’acquisition, des indices et un état qualité.<br/>'
    '<b>Dans analysis :</b> Analyse 1 - N Prévision ; Prévision 0 - N Signalement. '
    'La prévision référence parcelId et la version de l’historique utilisé, sans clé étrangère inter-base.')
callout('Règle importante',
    'analysis-service ne fait pas de requête SQL dans la base orchard. FastAPI ne lit pas directement les tables Spring. '
    'Un même serveur PostgreSQL est possible en développement, avec des bases ou schémas privés et des comptes distincts. '
    'Cette séparation logique doit être réellement imposée par les permissions.')
h('Pourquoi ne pas garder un unique orchard-service ?')
add('C’est une option minimale possible, mais il gérerait alors parcelles, imports, prévisions, jobs et signalements. '
    'Deux domaines métier offrent un meilleur équilibre ici : des frontières visibles pour la conception et les tests, sans multiplier les petits services. '
    'Un service de notification séparé deviendrait pertinent si plusieurs canaux et règles de livraison apparaissent.')

chapter(5,'Suivre une prévision individuelle',
    'Le calcul peut rester synchrone lorsque les observations sont déjà disponibles et que le modèle répond rapidement.')
story.append(sequence())
add('Dans ce diagramme de séquence, traits pleins = requêtes ; pointillés = réponses. Il n’y a pas de broker dans ce parcours. '
    'Les vérifications d’autorisation sont assurées par les services et les échanges internes sont authentifiés.','small')
h('Ce que fait réellement analysis-service')
add('<b>Avant le calcul :</b> vérifier l’accès à la parcelle, le mois demandé et la présence de six mois consécutifs acceptés. '
    'Fixer la version du modèle et l’instantané d’entrée.<br/>'
    '<b>Pendant le calcul :</b> envoyer à FastAPI une fenêtre 6 x 6 dans l’ordre attendu. '
    'Recevoir la valeur prédite, la version effectivement utilisée et les éventuels rejets de validation.<br/>'
    '<b>Après le calcul :</b> enregistrer la prévision et sa traçabilité avant de renvoyer le résultat.')
callout('Consulter et calculer sont deux actions différentes',
    '<b>GET</b> lit une prévision déjà enregistrée ; <b>POST</b> demande un nouveau traitement. '
    'Ainsi, un clic ou un rafraîchissement de la fiche ne crée pas une série de nouvelles prévisions. '
    'Une demande répétée avec la même clé d’idempotence peut retrouver le même résultat. [S3]')
h('Le modèle est chargé une fois')
add('FastAPI charge au démarrage les poids du GRU, ses normalisateurs et les métadonnées nécessaires. '
    'Il réutilise ce modèle pour les requêtes. Le registre n’est pas téléchargé à chaque clic. '
    'Cela conserve le comportement de la chaîne IA existante sans réentraînement.')

chapter(6,'Comprendre l’asynchrone',
    'L’asynchrone permet à un traitement de continuer après la réponse HTTP. Le navigateur suit son avancement au lieu d’attendre la fin.')
callout('Le point à corriger dans l’idée initiale',
    'Calculer 561 prévisions n’est pas, à lui seul, une preuve de traitement long : notre inférence est rapide. '
    'RabbitMQ se justifie pour des traitements différés avec suivi et reprise : imports importants, campagnes d’analyse, '
    'ou future acquisition satellitaire. Une prévision individuelle n’en a pas besoin.',AMBER)
story.append(asynchronous())
h('Rôle de chaque élément')
add('<b>analysis-service</b> crée un job et renvoie <b>202 Accepted</b> avec son identifiant. '
    '<b>RabbitMQ</b> transporte la commande de traitement. Le <b>worker analyse</b> récupère les données par API, '
    'appelle FastAPI puis enregistre les résultats dans la base de son domaine. '
    'Il peut être un second processus du même service, avec le même propriétaire de données.')
table(['État visible','Signification'],[
    ['QUEUED / RUNNING','Traitement accepté, puis en cours.'],
    ['SUCCEEDED / PARTIAL','Tous les résultats sont disponibles, ou certaines parcelles ont échoué avec une cause conservée.'],
    ['FAILED','Échec explicite ; pas de résultat inventé et pas de boucle de reprise sans limite.'],
], [170,W-170])
add('Les acquittements, reprises limitées et messages en échec doivent être prévus. Une rediffusion ne doit pas créer deux résultats identiques. '
    'Pour fiabiliser l’écriture en base et la publication du message, une boîte d’envoi transactionnelle (outbox) est une option à concevoir. [S4]')
add('<b>Progression :</b> commencer par une interrogation périodique de GET /api/analyses/{id}. SSE peut être ajouté ensuite ; WebSocket n’est pas nécessaire pour afficher uniquement une progression.','small')

chapter(7,'Écrire les contrats avant le code',
    'Un contrat dit ce qu’un appel accepte, ce qu’il renvoie et comment il échoue. Il protège les frontières entre services.')
table(['API proposée','Service','Comportement'],[
    ['GET /api/parcels','Orchard','Parcelles autorisées, géométries et disponibilité des données.'],
    ['GET /api/parcels/{id}/observations','Orchard','Historique daté et indicateurs qualité.'],
    ['POST /api/analyses','Analysis','Demande un calcul ; 201 si résultat créé immédiatement, ou 202 si traitement différé.'],
    ['GET /api/analyses/{id}','Analysis','État du job, progression et références de résultats.'],
    ['GET /api/parcels/{id}/forecasts/latest','Analysis','Dernière prévision accessible, avec son mois cible.'],
    ['POST /v1/forecast','FastAPI interne','Fenêtre vérifiée, modèle autorisé et prédiction en unités NDVI.'],
], [232,66,W-298])
h('Le contrat du modèle')
add('La fenêtre comporte exactement <b>six mois consécutifs et six variables par mois</b>, dans l’ordre '
    '<b>NDVI, SAVI, red, nir, month_sin, month_cos</b>. Les valeurs doivent être finies, les mois ordonnés et '
    'les normalisateurs identiques à ceux de l’entraînement. L’adaptateur FastAPI s’appuie sur le manifeste de préparation existant. [S2]')
h('Ce que nous conservons pour expliquer une prévision')
add('<b>parcelId</b> et exploitation autorisée ; <b>targetMonth</b> ; fin d’historique ; date du calcul ; '
    '<b>modelVersion</b> et version du prétraitement ; identifiant ou empreinte de l’instantané d’entrée ; '
    'valeur prédite ; état qualité ; identifiant de requête. La date d’exécution et le mois cible sont deux informations différentes.')
h('Messages proposés pour les traitements différés')
add('<b>analysis.batch.requested.v1</b> : commande consommée par le worker analyse.<br/>'
    '<b>analysis.completed.v1</b> : événement émis après enregistrement des résultats.<br/>'
    'Enveloppe commune : messageId, jobId, version du schéma, date, correlationId et périmètre d’exploitation. '
    'Le catalogue précise le producteur, la queue et le consommateur. Une simple publication HTTP ne suffit pas à définir ce contrat.')
add('<b>Erreurs à distinguer :</b> 401 non authentifié, 403 non autorisé, 404 ressource introuvable, '
    '422 historique incompatible, 503 inférence indisponible. Les données d’une autre exploitation ne doivent pas être exposées par les messages d’erreur.','small')

chapter(8,'Choisir la stack avec mesure',
    'Chaque composant doit répondre à un besoin concret. Les outils d’infrastructure ne sont pas tous des microservices métier.')
table(['Choix','Raison et limite'],[
    ['<b>Next.js / React / TypeScript</b>','Choix confirmé de votre équipe. Interface, routage des pages et composants interactifs. Les appels métier passent par la Gateway ; les règles d’accès métier restent côté services. [S5]'],
    ['<b>Spring Boot + Gateway</b>','Deux domaines métier indépendants et une entrée commune. OpenAPI pour les contrats ; WebClient pour les appels internes, avec délais d’attente définis.'],
    ['<b>Keycloak + Spring Security</b>','Identité centralisée, rôles et validation des JWT dans les services. Vérifier aussi la parcelle et l’exploitation autorisées. Les appels internes utilisent une identité adaptée. [S6]'],
    ['<b>PostgreSQL / PostGIS</b>','Données métier relationnelles et géométries des parcelles. Comptes propres par domaine ; migrations de schéma versionnées.'],
    ['<b>Docker Compose</b>','Déploiement local reproductible et résolution par nom de service. Eureka n’est pas nécessaire pour cette topologie locale fixe. [S7]'],
    ['<b>RabbitMQ</b>','Pour la variante de traitement différé avec suivi et reprise. Son ajout doit être justifié par le scénario réellement retenu.'],
    ['<b>MLflow + stockage objet</b>','MLflow décrit et versionne les modèles ; les artefacts peuvent résider dans MinIO. MLflow conserve ses métadonnées dans son propre stockage, séparé des données métier. [S8]'],
], [156,W-156])
h('Configuration, santé et supervision')
add('Au départ : configuration externalisée, secrets hors dépôt, journaux structurés et identifiant de corrélation. '
    'Prévoir des endpoints de santé et de disponibilité : un processus FastAPI démarré mais sans modèle chargé ne doit pas être considéré prêt. '
    'Actuator, des métriques et des traces pourront rendre visibles latences, erreurs et jobs bloqués.')
callout('Décisions d’infrastructure à expliquer au professeur',
    'Service discovery : DNS Docker pour le déploiement local. Configuration : fichiers et variables externalisés ; '
    'Config Server à ajouter si la centralisation devient nécessaire ou si l’évaluation l’exige explicitement. '
    'Documenter ces choix répond à la consigne ; empiler les composants du schéma de référence sans besoin serait moins défendable.')

chapter(9,'Éviter les erreurs de sens',
    'Une application peut fonctionner techniquement et présenter une information trompeuse. Ces règles préservent le sens de nos résultats IA.')
table(['Situation','Comportement correct'],[
    ['<b>Comparer deux mois différents</b>','Comparer l’observation du mois M à une prévision de M produite avec les seuls mois précédents. Le NDVI observé de juin ne se compare pas à la prévision de juillet.'],
    ['<b>Afficher une alerte de stress</b>','Parler d’écart de NDVI ou de vigueur spectrale à examiner. Le modèle ne valide pas un diagnostic hydrique ni une recommandation d’irrigation.'],
    ['<b>Ajouter une marge autour de la courbe</b>','Ne pas présenter le RMSE global comme un intervalle individuel. Un intervalle prédictif nécessite une méthode de calibration et une vérification de couverture.'],
    ['<b>Réutiliser un ancien résultat</b>','Afficher son mois cible, sa date et son statut. En cas de panne, montrer l’indisponibilité du nouveau calcul, même si un historique reste consultable.'],
    ['<b>Dessiner une nouvelle parcelle</b>','Créer sa géométrie ne crée pas ses six mois d’historique. Prévoir un import ou une future acquisition avant d’autoriser la prévision.'],
    ['<b>Un mois manque</b>','Signaler les données insuffisantes. Ne pas interpoler silencieusement : le protocole actuel exige des mois réellement observés.'],
    ['<b>Programmer chaque premier du mois</b>','Déclencher une analyse lorsque les observations nécessaires sont disponibles et contrôlées ; tenir compte du délai des acquisitions.'],
], [156,W-156])
h('Une chronologie simple')
callout('Exemple de démonstration, pas une nouvelle expérience',
    '<b>Janvier à juin 2025 :</b> six observations servent à prévoir juillet 2025.<br/>'
    '<b>Quand juillet est observé :</b> l’écart est calculé face à cette prévision déjà enregistrée.<br/>'
    '<b>En décembre 2026 :</b> consulter cet exemple reste une démonstration historique ; il ne représente pas l’état courant de la parcelle.',AMBER)
add('Le seuil d’un signalement n’a pas encore été validé pour cette application. Sa définition devra séparer une règle de démonstration '
    'd’une règle agronomique évaluée. Le simple endpoint /anomalies ne crée pas cette validation.','small')

chapter(10,'Avancer dans le bon ordre',
    'Nous pouvons conserver la réflexion du professeur : architecture et conception détaillée d’abord, développement ensuite.')
table(['Étape','Livrable et décision attendue'],[
    ['<b>Sprint 1</b><br/>Architecture<br/>3 jours proposés [S1]',
     'Besoins et acteurs ; fiches des trois services ; responsabilités et stockages ; matrice REST / messages ; sécurité et résilience ; '
     'schéma annoté ; justification des outils. Statuer sur le périmètre de la variante asynchrone.'],
    ['<b>Sprint 2</b><br/>Conception détaillée<br/>3 jours proposés [S1]',
     'BPMN des parcours ; cas d’utilisation ; classes et cardinalités par service ; séquences synchrones et asynchrones ; '
     'schémas de données ; API, DTO et codes de réponse ; catalogue des messages ; architecture interne.'],
    ['<b>Construction 1</b><br/>Parcours minimal',
     'Docker Compose, identité, Gateway et orchard-service. Import contrôlé de l’historique existant, carte et droits d’accès.'],
    ['<b>Construction 2</b><br/>Prévision complète',
     'FastAPI avec artefacts figés ; analysis-service ; calcul individuel ; résultat daté et enregistré ; affichage Next.js.'],
    ['<b>Construction 3</b><br/>Traitements différés',
     'Ajouter jobs, worker et RabbitMQ si le scénario retenu le nécessite ; progression, reprise et déduplication. '
     'L’ingestion satellitaire automatique reste une évolution identifiée.'],
], [143,W-143])
h('Comment saurons-nous que le parcours fonctionne ?')
bullet('Accès métier :','un exploitant ne peut ni lire ni analyser une parcelle d’une autre exploitation non autorisée.')
bullet('Fidélité IA :','à fenêtre et artefact identiques, FastAPI reproduit la prédiction de la chaîne existante à une tolérance numérique documentée.')
bullet('Chronologie :','le mois cible, les six entrées et leurs dates sont vérifiés ; aucune observation future n’entre dans la prévision.')
bullet('Résilience :','une panne donne un état explicite ; la reprise d’un job ne crée pas de doublon.')
bullet('Traçabilité :','une prévision peut être reliée à son modèle, ses entrées et son utilisateur demandeur.')
callout('Décisions encore ouvertes',
    'Valider ensemble les écrans prioritaires, le niveau d’automatisation des imports et le scénario asynchrone réellement démontré. '
    'La règle des signalements et les intervalles prédictifs restent des fonctionnalités à définir et à évaluer. '
    'Ce rapport facilite ces décisions ; il ne remplace pas tous les livrables UML et BPMN demandés.')

chapter(11,'Vocabulaire et références',
    'Quelques définitions pour relire le schéma et retrouver les sources du raisonnement.')
table(['Terme','Sens dans OliveSmart'],[
    ['Microservice','Application déployable séparément, avec une responsabilité et des données dont elle est propriétaire.'],
    ['Gateway / IAM','Entrée commune des API / gestion des identités et des accès.'],
    ['REST / asynchrone','Réponse attendue à un appel HTTP / traitement poursuivi avec un résultat consultable plus tard.'],
    ['Worker / job','Processus exécutant une tâche / demande persistée avec un identifiant et un état.'],
    ['Idempotence / outbox','Reprise sans résultat doublonné / publication fiable préparée avec l’écriture métier en base.'],
    ['Inférence / artefact','Exécution d’un modèle appris / paquet versionné de poids, normalisateurs et métadonnées.'],
], [130,W-130])
h('Sources et statut')
refs=[
 ('S1','Support du professeur : Taches Projet MS.pdf, pp. 1-3, et consigne illustrée « Tracer l’architecture microservices ». Sources des sprints et des livrables ; architecture explicitement adaptable.',None),
 ('S2','Projet local : manifeste de data/processed/multidataset/sentinel_ndvi et sélection dans outputs/benchmarks/sentinel_enriched_active_20261205. Sources des effectifs, variables et modèle retenu.',None),
 ('S3','RFC 9110, sémantique HTTP : méthodes sûres et traitement POST.','https://www.rfc-editor.org/rfc/rfc9110.html'),
 ('S4','RabbitMQ : acquittements consommateurs et confirmations de publication.','https://www.rabbitmq.com/docs/confirms'),
 ('S5','Next.js : composants serveur et client, notamment pour les interactions navigateur.','https://nextjs.org/docs/app/getting-started/server-and-client-components'),
 ('S6','Spring Security : validation des JWT dans les resource servers.','https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html'),
 ('S7','Docker Compose : réseau et découverte par nom de service.','https://docs.docker.com/compose/how-tos/networking/'),
 ('S8','MLflow : séparation entre métadonnées et artefacts, stockage compatible S3.','https://mlflow.org/docs/latest/self-hosting/architecture/artifact-store/'),
]
for key,title,url in refs:
    text=f'<b>[{key}]</b> '+escape(title)
    if url:text+=f' <link href="{url}" color="#275D78">Documentation officielle</link>.'
    add(text,'ref')
add('Sources techniques consultées le 6 décembre 2026. Aucun numéro de version de stack n’est figé dans ce rapport : '
    'la compatibilité et les versions supportées seront choisies lors de l’initialisation du projet. '
    'Tous les schémas de ce rapport sont créés pour expliquer l’architecture proposée.','small')

class NumberedCanvas(canvas.Canvas):
    def __init__(self,*args,**kwargs):super().__init__(*args,**kwargs);self.states=[]
    def showPage(self):self.states.append(dict(self.__dict__));self._startPage()
    def save(self):
        total=len(self.states)
        for state in self.states:
            self.__dict__.update(state)
            self.saveState();self.setFillColor(GREEN);self.rect(0,826,595.28,16,fill=1,stroke=0)
            self.setFont('Arial-Bold',8);self.drawString(45,805,'OLIVESMART')
            self.setFillColor(MUTED);self.setFont('Arial',8);self.drawRightString(550,805,'Réflexion microservices / proposition de conception')
            self.setStrokeColor(C('#D4DED7'));self.line(45,35,550,35)
            self.setFont('Arial',8);self.drawString(45,22,'6 décembre 2026 - Document pédagogique')
            self.drawRightString(550,22,f'{self._pageNumber} / {total}');self.restoreState()
            super().showPage()
        super().save()

doc=SimpleDocTemplate(str(OUT),pagesize=(595.28,841.89),leftMargin=45,rightMargin=45,
    topMargin=57,bottomMargin=49,title='OliveSmart - Comprendre la proposition d’architecture microservices',
    author='OliveSmart - Note de conception',subject='Raisonnement, responsabilités, scénarios et choix techniques')
doc.build(story,canvasmaker=NumberedCanvas)
print(OUT)
