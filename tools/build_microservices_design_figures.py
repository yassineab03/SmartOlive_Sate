"""Original UML/BPMN-inspired conception figures, exported as PNG and SVG."""
from pathlib import Path
import json
import textwrap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Ellipse, Circle, Polygon, FancyArrowPatch

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT if (ROOT/'main.tex').is_file() else ROOT/'output/OliveSmart_Conception_LaTeX'
FIG=OUT/'figures';SRC=OUT/'diagrammes_svg'
FIG.mkdir(parents=True,exist_ok=True);SRC.mkdir(exist_ok=True)
G='#285547';INK='#20372e';GRAY='#718078';GREEN='#edf5ef';BLUE='#eaf2f9';VIOLET='#f0ebf7';AMBER='#fff1d6'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':12,'svg.fonttype':'none','savefig.facecolor':'white'})
catalog=[]
def canvas(h=100,size=(10,8)):
    fig,ax=plt.subplots(figsize=size);ax.set(xlim=(-1,101),ylim=(-3,h+2));ax.axis('off');return fig,ax
def txt(ax,x,y,s,size=12,bold=False,color=INK,ha='center',va='center',**kw):
    return ax.text(x,y,s,fontsize=size,fontweight='bold' if bold else 'normal',color=color,ha=ha,va=va,**kw)
def box(ax,x,y,w,h,title,sub='',fill=GREEN,dashed=False):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.15,rounding_size=1',facecolor=fill,edgecolor=G,lw=1.1,linestyle='--' if dashed else '-',zorder=3))
    if sub:
        txt(ax,x+w/2,y+h*.66,title,12.5,True);txt(ax,x+w/2,y+h*.31,sub,11)
    else:txt(ax,x+w/2,y+h/2,title,12.5,True)
def edge(ax,pts,label='',dashed=False,arrow=True,pos=None,color=G,size=10.5):
    for a,b in zip(pts,pts[1:]):
        last=b==pts[-1]
        if arrow and last:
            ax.add_patch(FancyArrowPatch(a,b,arrowstyle='->' if dashed else '-|>',mutation_scale=12,lw=1.05,color=color,linestyle='--' if dashed else '-',zorder=2))
        else:ax.plot([a[0],b[0]],[a[1],b[1]],color=color,lw=1.05,ls='--' if dashed else '-')
    if label:
        a,b=pts[0],pts[-1];x,y=pos or ((a[0]+b[0])/2,(a[1]+b[1])/2+2)
        txt(ax,x,y,label,size,color=color,bbox=dict(fc='white',ec='none',pad=.7))
def save(fig,name,title):
    fig.subplots_adjust(left=.025,right=.975,bottom=.035,top=.97)
    fig.savefig(FIG/(name+'.png'),dpi=240)
    fig.savefig(SRC/(name+'.svg'))
    plt.close(fig);catalog.append(dict(file=name+'.png',title=title))
def actor(ax,x,y,label):
    ax.add_patch(Circle((x,y+4),1.6,fill=False,ec=INK,lw=1.2))
    for p,q in [((x,y+2.4),(x,y-2)),((x-3,y+1),(x+3,y+1)),((x,y-2),(x-2.5,y-5)),((x,y-2),(x+2.5,y-5))]:
        ax.plot([p[0],q[0]],[p[1],q[1]],color=INK,lw=1.2)
    txt(ax,x,y-8,label,10.7)
def uc(ax,x,y,label,w=37,h=11):
    ax.add_patch(Ellipse((x,y),w,h,facecolor=GREEN,edgecolor=G,lw=1,zorder=3));txt(ax,x,y,label,11.5)
def boundary(ax,x=22,y=6,w=57,h=83,title='OliveSmart'):
    ax.add_patch(Rectangle((x,y),w,h,fill=False,ec=G,lw=1.2));txt(ax,x+w/2,y+h-4,title,13,True)
def klass(ax,x,y,w,h,name,attrs,ops=()):
    ax.add_patch(Rectangle((x,y),w,h,facecolor='white',edgecolor=G,lw=1.2))
    ax.add_patch(Rectangle((x,y+h-6),w,6,facecolor=GREEN,edgecolor=G,lw=.8));txt(ax,x+w/2,y+h-3,name,14,True)
    cur=y+h-9
    for s in attrs:txt(ax,x+1,cur,s,13.5,ha='left');cur-=4.3
    if ops:
        ax.plot([x,x+w],[cur+1,cur+1],color=G,lw=.7)
        for s in ops:txt(ax,x+1,cur-2,s,11.2,ha='left');cur-=4.3
def assoc(ax,a,b,left,right,label='',pos=None):
    edge(ax,[a,b],label,arrow=False,pos=pos,size=12)
    dx,dy=b[0]-a[0],b[1]-a[1]
    if abs(dx)>abs(dy):
        direction=1 if dx>0 else -1
        txt(ax,a[0]+direction,a[1]+3,left,12);txt(ax,b[0]-direction,b[1]-3,right,12)
    else:txt(ax,a[0]+3,a[1]-2,left,12);txt(ax,b[0]+4,b[1]+2,right,12)

# 01: Core architecture, with an explicitly separate batch profile.
fig,ax=canvas()
box(ax,39,85,23,10,'Next.js / React','Interface web',BLUE)
box(ax,3,66,25,12,'Keycloak','OIDC / identité',AMBER)
box(ax,39,66,23,12,'API Gateway','Spring Cloud Gateway')
box(ax,2,43,28,13,'orchard-service','Parcelles et observations\nSpring Boot')
box(ax,70,43,28,13,'analysis-service','Prévisions, jobs, signalements\nSpring Boot')
box(ax,2,23,28,11,'Base orchard','PostgreSQL / PostGIS',BLUE)
box(ax,70,23,28,11,'Base analysis','PostgreSQL',BLUE)
box(ax,38,18,24,14,'ai-inference-service','FastAPI / modèle figé',VIOLET)
box(ax,38,0,24,10,'Artefacts versionnés','Poids + normalisateurs',VIOLET)
box(ax,2,0,28,12,'Profil batch','RabbitMQ + worker\nvoir figure 09',AMBER,True)
edge(ax,[(50.5,85),(50.5,78)],'API',pos=(58,81.5))
edge(ax,[(28,72),(33,72),(33,90),(39,90)],'Connexion OIDC',True,pos=(15,87))
edge(ax,[(50.5,66),(50.5,62),(16,62),(16,56)])
edge(ax,[(50.5,62),(84,62),(84,56)])
edge(ax,[(70,49.5),(30,49.5)],'REST : historique',pos=(50,52.5))
edge(ax,[(16,43),(16,34)])
edge(ax,[(84,43),(84,34)])
edge(ax,[(75,43),(75,38),(50,38),(50,32)],'REST : prédiction',pos=(51,41))
edge(ax,[(50,18),(50,10)])
txt(ax,86,7,'Données privées\npar domaine',11,color=GRAY)
save(fig,'fig01_architecture','Architecture logique et frontières des services')

# 02: Global use cases.
fig,ax=canvas();boundary(ax,20,5,60,88,'OliveSmart : périmètre fonctionnel')
actor(ax,7,71,'Exploitant');actor(ax,94,64,'Technicien');actor(ax,7,22,'Administrateur')
for a,b in [((10,71),(34,77)),((10,71),(34,60)),((10,71),(34,43)),((91,64),(66,77)),((91,64),(66,60)),((91,64),(66,43)),((91,64),(66,26)),((10,22),(34,9))]:edge(ax,[a,b],arrow=False,color=GRAY)
uc(ax,50,77,'Consulter l’historique\net comparer des années',44,11)
uc(ax,50,60,'Demander et consulter\nune prévision mensuelle',44,11)
uc(ax,50,43,'Suivre les analyses\net examiner les écarts',44,11)
uc(ax,50,26,'Gérer parcelles\net imports autorisés',44,11)
uc(ax,50,9,'Gérer comptes, affectations\net configuration autorisée',46,9)
txt(ax,50,-.2,'Authentification préalable ; les droits portent aussi sur chaque exploitation.',10.5,color=GRAY)
save(fig,'fig02_cas_utilisation_global','Cas d’utilisation globaux')

# 03: Orchard cases.
fig,ax=canvas();boundary(ax,title='orchard-service')
actor(ax,8,69,'Utilisateur\nautorisé');actor(ax,92,44,'Technicien');actor(ax,8,22,'analysis-service\n(acteur technique)')
for a,b in [((11,69),(32,73)),((89,44),(69,52)),((89,44),(69,33)),((11,22),(32,16))]:edge(ax,[a,b],arrow=False,color=GRAY)
for y,label in [(73,'Consulter carte\net observations'),(52,'Créer / modifier\nune parcelle autorisée'),(33,'Importer un historique\net vérifier sa qualité'),(16,'Fournir un instantané\nde six mois')]:uc(ax,50,y,label,42,11)
save(fig,'fig03_uc_orchard','Cas d’utilisation du service parcelles')

# 04: Analysis cases.
fig,ax=canvas();boundary(ax,title='analysis-service')
actor(ax,8,72,'Utilisateur\nautorisé');actor(ax,92,43,'Technicien');actor(ax,8,20,'Worker analyse\n(acteur technique)')
for a,b in [((11,72),(31,74)),((11,72),(31,56)),((89,43),(70,38)),((11,20),(31,19))]:edge(ax,[a,b],arrow=False,color=GRAY)
for y,label in [(74,'Demander / consulter\nune prévision'),(56,'Demander un lot\net suivre sa progression'),(38,'Examiner et clôturer\nun signalement'),(19,'Exécuter un lot\net persister ses résultats')]:uc(ax,50,y,label,42,11)
save(fig,'fig04_uc_analysis','Cas d’utilisation du service analyses')

# 05: AI cases, explicit includes are dependencies toward included cases.
fig,ax=canvas();boundary(ax,title='ai-inference-service')
actor(ax,8,47,'analysis-service\nou worker');actor(ax,92,74,'Supervision')
edge(ax,[(11,47),(32,47)],arrow=False,color=GRAY);edge(ax,[(89,74),(69,75)],arrow=False,color=GRAY)
uc(ax,50,75,'Consulter santé\net disponibilité',40,10)
uc(ax,50,47,'Produire une prévision\navec un modèle chargé',43,12)
uc(ax,50,25,'Valider la fenêtre\net appliquer les scalers',43,12)
edge(ax,[(50,41),(50,31)],'« include »',True,pos=(66,36),size=10.5)
txt(ax,50,11,'Aucune gestion des comptes ni base métier.',11,color=GRAY)
save(fig,'fig05_uc_inference','Cas d’utilisation du service d’inférence')

# 06: BPMN-style single pool with service lanes. Sequence flows can cross lanes.
fig,ax=plt.subplots(figsize=(12,6));ax.set(xlim=(-1,164),ylim=(-8,69));ax.axis('off')
for i,(name,y) in enumerate([('Interface',45),('Analysis',30),('Orchard',15),('FastAPI',0)]):
    ax.add_patch(Rectangle((2,y),160,15,fc='white' if i%2 else '#f3f7f4',ec=GRAY,lw=.7))
    ax.add_patch(Rectangle((2,y),18,15,fc=GREEN,ec=GRAY,lw=.7));txt(ax,11,y+7.5,name,13,True)
def task(x,y,label,w=19):
    ax.add_patch(FancyBboxPatch((x,y),w,9,boxstyle='round,pad=.1,rounding_size=1',fc='white',ec=G,lw=1.1));txt(ax,x+w/2,y+4.5,label,13)
def event(x,y,end=False):ax.add_patch(Circle((x,y),1.6,fc='white',ec=G,lw=2.5 if end else 1.1))
event(25,52.5);task(32,48,'Demander\nune prévision');task(32,33,'Vérifier droits\net paramètres')
task(58,18,'Fournir\nl’historique',21)
ax.add_patch(Polygon([(88,41),(92,37.5),(88,34),(84,37.5)],fc='white',ec=G,lw=1.1));txt(ax,88,37.5,'X',13,True)
task(98,33,'Préparer\nla fenêtre');task(98,3,'Exécuter\nle modèle');task(124,33,'Enregistrer\nla prévision');task(124,48,'Afficher\nle résultat')
event(153,52.5,True);event(88,52.5,True)
edge(ax,[(26.6,52.5),(32,52.5)])
edge(ax,[(41.5,48),(41.5,42)])
edge(ax,[(51,37.5),(68.5,37.5),(68.5,27)])
edge(ax,[(79,22.5),(88,22.5),(88,34)])
edge(ax,[(88,41),(88,50.9)],'non',pos=(94,46),size=10)
edge(ax,[(92,37.5),(98,37.5)],'oui',pos=(95,41.5),size=10)
edge(ax,[(107.5,33),(107.5,12)])
edge(ax,[(117,7.5),(133.5,7.5),(133.5,33)])
edge(ax,[(133.5,42),(133.5,48)])
edge(ax,[(143,52.5),(151.4,52.5)])
txt(ax,88,64,'Historique compatible ?\nFin sans prévision si insuffisant',12.5)
txt(ax,82,-5,'Un pool OliveSmart. Traits pleins : flux de séquence. Passerelle X : choix exclusif.',12,color=GRAY)
save(fig,'fig06_bpmn_prevision','Processus métier BPMN de la prévision individuelle')

def seq(name,title,participants,steps,footer):
    n=len(participants);fig,ax=canvas(100,(11,8));xs=[6+i*88/(n-1) for i in range(n)]
    for x,label in zip(xs,participants):
        box(ax,x-6,88,12,9,label,fill=BLUE)
        ax.plot([x,x],[7,88],color='#b3c2b9',lw=.8,ls='--')
    gap=min(7,76/max(len(steps)-1,1))
    for i,(a,b,label,reply) in enumerate(steps):
        y=83-i*gap
        label=textwrap.fill(f'{i+1}. {label}',width=38 if abs(a-b)>1 else 29)
        edge(ax,[(xs[a],y),(xs[b],y)],label,reply,pos=((xs[a]+xs[b])/2,y+(3.3 if '\n' in label else 2)),size=12)
    txt(ax,50,1,textwrap.fill(footer,105),11,color=GRAY)
    save(fig,name,title)
seq('fig07_sequence_historique','Consultation de l’historique par année',
    ['Next.js','Gateway','Orchard','Base\norchard'],[
    (0,1,'GET observations?year=2024',False),(1,2,'JWT + requête autorisée',False),
    (2,3,'Lire les observations de la parcelle',False),(3,2,'Mois, NDVI et qualité',True),
    (2,1,'200 + historique annuel',True),(1,0,'Courbe et mois manquants',True)],
    'Aucun appel IA pour consulter ou comparer un historique.')
seq('fig08_sequence_prevision','Séquence synchrone de prévision',
    ['Next.js','Gateway','Analysis','Orchard','FastAPI','Base\nanalysis'],[
    (0,1,'POST /api/analyses',False),(1,2,'Routage et identité',False),
    (2,3,'Historique autorisé avant mois cible',False),(3,2,'Six mois et version des observations',True),
    (2,4,'POST /v1/forecast : fenêtre 6 x 6',False),(4,2,'NDVI prédit + version du modèle',True),
    (2,5,'Persister entrées, résultat, traçabilité',False),(5,2,'Transaction confirmée',True),
    (2,1,'201 + prévision enregistrée',True),(1,0,'Afficher mois cible et résultat',True)],
    'Historique incompatible : rejet explicite avant l’appel IA ; modèle indisponible : échec explicite.')
seq('fig09_sequence_batch','Séquence asynchrone et reprises',
    ['Next.js','Analysis','Base\nanalysis','RabbitMQ','Worker\nanalyse','FastAPI'],[
    (0,1,'POST batch (via Gateway)',False),
    (1,2,'Transaction : job + items + outbox',False),(1,0,'202 + jobId',True),
    (1,3,'Relais outbox : commande versionnée',False),(3,4,'Livrer le message',False),
    (4,5,'POST forecast',False),(5,4,'Prédictions ou rejet',True),
    (4,2,'Résultats + progression + message traité',False),(4,3,'ACK après persistance',True),
    (0,1,'GET état du job (via Gateway)',False),(1,0,'État et résultats persistés',True)],
    'Gateway et appel Orchard omis pour la lisibilité ; le worker appartient au domaine Analysis.')

# 10: Business classes only: French names, no storage types or framework details.
fig,ax=canvas(100,(11,8))
klass(ax,2,65,31,25,'Exploitation',['Nom','Localisation'])
klass(ax,67,65,31,25,'Utilisateur',['Nom','Rôle : exploitant, technicien', 'ou administrateur'])
klass(ax,2,17,34,28,'Parcelle',['Nom','Surface','Localisation sur la carte'])
klass(ax,62,13,36,34,'Observation mensuelle',['Mois et année','NDVI observé','Date de l’observation','Qualité des données'])
assoc(ax,(33,77),(67,77),'0..*','0..*','accès autorisé',(50,81))
assoc(ax,(17,65),(17,45),'1','0..*','regroupe',(32,55))
assoc(ax,(36,31),(62,31),'1','0..*','possède',(49,36))
txt(ax,50,4,'Lecture : une parcelle possède plusieurs observations, chacune correspondant à une parcelle et un mois.',10.5,color=GRAY)
save(fig,'fig10_classes_orchard','Classes métier : exploitations, parcelles et historique')

# 11: Requests, forecasts and flags in domain vocabulary.
fig,ax=canvas(100,(11,8))
klass(ax,1,68,30,24,'Utilisateur',['Nom','Rôle'])
klass(ax,65,65,34,30,'Demande d’analyse',['Date de la demande','Mois à prévoir','État de la demande','Une ou plusieurs parcelles'])
klass(ax,1,21,30,24,'Parcelle',['Nom','Exploitation concernée'])
klass(ax,65,18,34,31,'Prévision NDVI',['Mois prévu','Valeur NDVI prévue','Date du calcul','Modèle utilisé'])
klass(ax,34,0,28,25,'Signalement',['Écart constaté','Date','État de traitement'])
assoc(ax,(31,80),(65,80),'1','0..*','effectue',(48,84))
assoc(ax,(82,65),(82,49),'1','0..*','produit',(95,57))
assoc(ax,(31,33),(65,33),'1','0..*','est concernée par',(48,38))
edge(ax,[(76,18),(76,9),(62,9)],arrow=False)
txt(ax,80,17,'1',10);txt(ax,64,13,'0..*',10)
txt(ax,76,3,'peut donner lieu à',10.5)
txt(ax,35,57,'Une demande peut produire plusieurs prévisions.\nChaque prévision concerne une parcelle et un mois.',10.5,color=GRAY)
save(fig,'fig11_classes_analysis','Classes métier : demandes, prévisions et signalements')

# 12: Business meaning of the history/model/forecast relationship.
fig,ax=canvas(100,(11,8))
klass(ax,1,65,35,29,'Historique de prévision',['Début de la période','Fin de la période','Six mois consécutifs'])
klass(ax,65,65,34,29,'Observation mensuelle',['Mois et année','Indices de végétation','Qualité des données'])
klass(ax,1,15,35,29,'Prévision mensuelle',['Mois suivant prévu','Valeur NDVI prévue','Date du calcul'])
klass(ax,65,15,34,29,'Modèle de prévision',['Nom du modèle','Version','Horizon : un mois'])
assoc(ax,(36,79),(65,79),'0..*','6','regroupe',(50,84))
assoc(ax,(18,65),(18,44),'1','0..*','sert à établir',(36,55))
assoc(ax,(65,29),(36,29),'1','0..*','produit',(50,35))
txt(ax,50,4,'Ce schéma explique les objets métier. Il ne représente pas de nouvelles tables dans le service IA.',10.5,color=GRAY)
save(fig,'fig12_classes_inference','Classes métier : historique utilisé et modèle de prévision')

# 13: Internal architecture, differentiated Spring/Python.
fig,ax=canvas(100,(11,8))
ax.add_patch(Rectangle((1,5),54,89,fc='#f7faf7',ec=G,lw=1));txt(ax,28,90,'Chaque service Spring Boot',14,True)
ax.add_patch(Rectangle((59,5),40,89,fc='#faf8fd',ec=G,lw=1));txt(ax,79,90,'Service FastAPI',14,True)
box(ax,12,73,32,10,'Controller / DTO');box(ax,12,51,32,11,'Application / Domain','Autorisations métier')
box(ax,3,25,23,12,'Repository','Données propres');box(ax,30,25,22,12,'Clients API','REST / broker')
box(ax,12,7,32,9,'Entity + Mapper')
box(ax,64,73,30,10,'Router / schémas',fill=VIOLET)
box(ax,64,51,30,11,'InferenceService','Validation de fenêtre',VIOLET)
box(ax,64,28,30,12,'ModelAdapter','Scalers + prédiction',VIOLET)
box(ax,64,8,30,10,'ModelBundle','Artefact figé',VIOLET)
for x in [28,79]:edge(ax,[(x,73),(x,62)])
edge(ax,[(21,51),(14,37)]);edge(ax,[(36,51),(41,37)]);edge(ax,[(14,25),(28,16)])
edge(ax,[(79,51),(79,40)]);edge(ax,[(79,28),(79,18)])
save(fig,'fig13_architecture_interne','Architecture interne Spring Boot et FastAPI')

# 14: Deployment profiles and private databases.
fig,ax=canvas(100,(11,8))
box(ax,36,87,28,10,'Navigateur','Next.js / React',BLUE)
ax.add_patch(Rectangle((1,1),98,81,fc='#f8faf8',ec=G,lw=1.2));txt(ax,50,78,'Déploiement local Docker Compose',14,True)
box(ax,6,58,25,12,'Next.js','UI / point d’accès',BLUE)
box(ax,38,58,25,12,'Gateway','API publiques')
box(ax,70,58,24,12,'Keycloak','Connexion OIDC',AMBER)
box(ax,6,36,25,12,'Orchard','Application Spring')
box(ax,38,36,25,12,'Analysis','Application Spring')
box(ax,70,36,24,12,'FastAPI','Modèle chargé',VIOLET)
box(ax,6,7,39,17,'PostgreSQL / PostGIS','Bases privées : orchard, analysis,\nKeycloak, MLflow (si activé)',BLUE)
box(ax,52,7,42,17,'Profils complémentaires','batch : RabbitMQ + worker\nregistry : MLflow + MinIO',AMBER,True)
edge(ax,[(50,87),(50,84),(18.5,84),(18.5,70)])
edge(ax,[(31,64),(38,64)])
edge(ax,[(50.5,58),(50.5,48)])
edge(ax,[(45,58),(45,53),(18.5,53),(18.5,48)])
edge(ax,[(18.5,36),(18.5,24)])
edge(ax,[(50,36),(50,29),(37,29),(37,24)])
save(fig,'fig14_deploiement','Déploiement local et profils d’infrastructure')

(OUT/'figures_manifest.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding='utf-8')
print('Generated',len(catalog),'original figures in',FIG)
