# Frontend OliveSmart

Application Next.js, React et TypeScript. Elle permet de se connecter, de parcourir ses parcelles dans une liste paginée et sur une carte, puis d’ouvrir une fiche et de choisir une année d’observations NDVI.

## Démarrer la démonstration

Prérequis de ce projet : Node.js 24 et npm. Depuis la racine, dans PowerShell :

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev -- --hostname 127.0.0.1
```

Ouvrir `http://127.0.0.1:3000` et cliquer sur **Remplir les identifiants de démo**, puis sur **Se connecter**. Le compte fictif `vide@olivesmart.test` utilise le même mot de passe de démonstration et permet de vérifier l’absence de parcelles. La bannière indique le mode simulé sur tous les écrans. Les polygones et observations de ce mode se trouvent dans `lib/demo.ts`.

Les contours GeoJSON s’affichent avec Leaflet, chargé dans le navigateur. Le fond OpenStreetMap nécessite un accès réseau depuis le navigateur. Recharts affiche les observations mensuelles acceptées. Un mois absent, rejeté ou sans NDVI reste sans mesure et la courbe garde l’interruption correspondante.

## Connecter la passerelle

Le navigateur appelle `/api/olivesmart/**` sur sa propre origine. Le serveur Next.js appelle la [Gateway](../backend/api-gateway/README.md) avec les variables suivantes.

| Variable | Valeur |
| --- | --- |
| `OLIVESMART_MODE` | `demo` par défaut. Passer à `gateway` pour activer les appels réels. |
| `OLIVESMART_GATEWAY_URL` | Origine de la gateway, sans chemin. Le BFF conserve les chemins `/api/auth/**` et `/api/parcels/**`. |
| `OLIVESMART_ORIGIN` | Origine exacte de l’interface côté navigateur, par exemple `http://127.0.0.1:3000` en local. Requise en mode `gateway`. En déploiement, utiliser l’origine HTTPS publique. |

Le BFF conserve les jetons en mémoire sur une instance Next.js. Le navigateur reçoit un identifiant de session dans un cookie `HttpOnly`, `SameSite=Lax`, avec `Secure` en HTTPS. Les écritures vérifient l’origine et exigent une requête JSON. Un renouvellement est partagé entre les requêtes concurrentes de la session. Le redémarrage de Next.js ferme les sessions locales. Plusieurs réplicas nécessitent un stockage de sessions et une sérialisation des renouvellements partagés.

Pour la recette réelle, utiliser un compte de test et des parcelles affectées par un administrateur. Vérifier la pagination, `availableYears`, les mois absents et le `404` commun aux parcelles absentes ou inaccessibles. Voir les [contrats communs](../docs/contracts/README.md) et le [contrat auth](../backend/auth-service/openapi.yaml).

## Vérifications

```powershell
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run test:unit
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
```

Playwright couvre le bureau, le mobile et une passerelle HTTP de test. Pour utiliser Chrome installé sur la machine, définir `PLAYWRIGHT_CHROME_CHANNEL=chrome` dans l’environnement de test. Définir `OLIVESMART_SCREENSHOTS=1` pour régénérer les captures dans [docs/screenshots](docs/screenshots).

Vitest et React Testing Library vérifient les composants ADMIN et les frontières
du BFF. `npm run test:unit` produit le rapport V8 remappé sur les sources TypeScript
dans `coverage/lcov.info`. Jenkins exécute ces tests et transmet ce rapport à
SonarQube ; les parcours Playwright restent exécutés séparément. Aucune exclusion
de couverture ni réduction du seuil de qualité n’est appliquée.

## Docker

Depuis la racine, démarrer le service `frontend` dans le projet Compose `olivesmart` :

```powershell
docker compose up -d --build --wait frontend
docker compose ps frontend
```

En mode démo, le frontend fonctionne seul. Pour ajouter le frontend à une pile
`gateway` déjà saine, conserver le même projet Compose et ses variables. Depuis
la racine, dans une fenêtre PowerShell dédiée à la recette :

```powershell
$env:OLIVESMART_MODE = "gateway"
$env:OLIVESMART_GATEWAY_URL = "http://api-gateway:8080"
$env:OLIVESMART_ORIGIN = "http://127.0.0.1:3000"
$env:FRONTEND_PORT = "3000"
docker compose --profile gateway --profile frontend up -d --build --no-deps --wait frontend
docker compose --profile gateway --profile frontend ps
```

Ouvrir exactement `http://127.0.0.1:3000`. Un autre hôte (y compris `localhost`)
ou port exige d’adapter `OLIVESMART_ORIGIN`, sinon les POST renvoient 403.
Si Next.js tourne sur Windows, utiliser `http://127.0.0.1:8080` pour
`OLIVESMART_GATEWAY_URL` avec le port publié par défaut. Le BFF interrompt
les appels courants après 8 secondes ; les prévisions disposent de 65 secondes.
La gateway limite leur réponse à 60 secondes et conserve les erreurs 502/503/504.


## Calcul et historique des prévisions

Dans une fiche parcelle, choisir le **mois cible** puis **Calculer la prévision**.
Le service attend exactement les six mois précédents, acceptés et complets, avec
NDVI, SAVI, rouge et NIR. Un manque de données renvoie 422 ; aucune interpolation
n'est effectuée. Un mois historique permet de vérifier le parcours même si les
dernières acquisitions ne sont pas encore disponibles.

Le résultat présente le NDVI prévu, les versions du modèle et du prétraitement,
les six entrées et les avertissements. **Consulter** recharge un calcul enregistré.
Chaque nouveau calcul réussi conserve une entrée distincte. Après une erreur
réseau, le même requestId est repris, y compris après rechargement de l'onglet
(sessionStorage, limité au compte et à la parcelle). **Préparer un nouveau calcul**
abandonne cette reprise. Changer le mois crée également une nouvelle demande.

En démonstration, les prévisions sont entièrement fictives et volatiles ; la
bannière l'indique. Le mode réel passe exclusivement par Next.js → Gateway →
Analysis → Orchard/FastAPI. Les jetons restent côté serveur.

Depuis la racine, après préparation du modèle et du fichier .env décrite dans
les guides inference/analysis :

```powershell
docker compose -f compose.yaml -f compose.full.yaml --profile full up -d --build --wait
```

Ouvrir exactement http://127.0.0.1:3000 et utiliser un compte réel ayant une
parcelle affectée. Le profil `full` active les sept services ; le fichier
`compose.full.yaml` connecte le frontend à la gateway et la gateway à Analysis.
Le mode démo seul reste disponible dans la configuration de base.

Les scénarios `tests/forecasts.spec.ts` couvrent calcul, détail, historique,
reprise après réponse perdue, expiration et affichage mobile. Les tests BFF
couvrent aussi le renouvellement d'un POST avec le même requestId, la validation,
l'origine et les erreurs amont sans exposer leur message interne.
Voir [la recette d'intégration](../docs/VALIDATION_PREVISIONS.md).

## Tableau de bord agricole

La navigation donne accès aux parcelles, à leurs variations NDVI et à un calendrier
récapitulatif des observations acceptées. La recherche et le filtre de région
portent sur la page de 20 parcelles chargée. Le total des parcelles correspond au
total accessible au compte ; la surface, les variations et les indicateurs NDVI
sont explicitement limités à cette page. Le NDVI moyen ne mélange pas les mois :
il agrège seulement les observations du dernier mois disponible sur cette page.
Les historiques de la dernière année de chaque parcelle sont chargés par groupes
de quatre. Une indisponibilité partielle est signalée ; aucun NDVI n’est imputé.

Le bouton de localisation sélectionne le véritable contour sur la carte ; le nom
de la parcelle ou son contour ouvre sa fiche. L’export CSV reprend les parcelles
de la page, leurs surfaces et leurs dernières observations acceptées. Les valeurs
susceptibles d’être interprétées comme des formules de tableur sont neutralisées.

Le calendrier montre la dernière année disponible par parcelle. Les mois absents
restent sans mesure. Il n’y a ni météo intégrée ni calendrier de futurs passages
satellite : ces informations ne sont pas fournies par les API actuelles. Le centre
d’aide explique le parcours ; les variations observées ne sont pas des diagnostics
agronomiques ni des alertes de stress hydrique. Les prévisions conservent le circuit
serveur existant et leur historique persistant en mode gateway.

## Espace administrateur

L’espace propose trois sections en mode réel :

- **Utilisateurs** : liste paginée, recherche par nom/email, filtre de rôle et création d’un compte ADMIN, FARMER ou AGRONOMIST. Aucun mot de passe ni hash n’est renvoyé par les listes.
- **Accès aux parcelles** : depuis « Gérer les parcelles » sur un compte, consulter les affectations, rechercher dans les parcelles finalisées et accorder un accès. Le retrait demande une confirmation et ne supprime ni la parcelle, ni ses observations, ni ses prévisions.
- **Mon compte** : modification du nom affiché et du mot de passe de l’administrateur connecté.

Les routes BFF `/api/olivesmart/admin/**` exigent une session ADMIN vérifiée auprès d’Auth. Les écritures exigent l’origine configurée et un corps JSON. Les UUID, champs et paramètres sont contrôlés ; les jetons restent côté serveur. L’affectation depuis cette interface concerne les comptes FARMER/AGRONOMIST actifs ; ADMIN dispose déjà d’un accès global. Le retrait reste possible sans exiger que le compte cible soit actif.

Les listes de comptes utilisent `GET /api/auth/users` et le détail `GET /api/auth/users/{id}`. La sélection des parcelles utilise `GET /api/admin/parcels`, avec recherche et filtre `assignedTo`. Orchard conserve uniquement les UUID d’utilisateurs et ne lit jamais la base Auth. Aucun nouveau schéma ni entraînement n’est requis.

Voir le [guide de gestion ADMIN](../docs/ADMINISTRATION.md) pour le parcours complet et les vérifications.

Le lien **Espace administrateur** permet à un compte ADMIN de modifier son nom
visible et son mot de passe. L’e-mail de connexion reste inchangé. Le changement
est enregistré par auth-service via les POST BFF `account/profile` et
`account/password`, puis la gateway et `/api/auth/me/profile|password`.
Le serveur détermine le compte à partir de la session et du JWT, jamais d’un ID
fourni par le navigateur. Le mot de passe actuel est exigé ; le nouveau doit
contenir 12 à 128 caractères et être différent du précédent. Il reste haché en
base. Le changement révoque toutes les familles de refresh du compte et ferme
ses sessions sur l’instance Next.js ; les JWT déjà émis expirent naturellement
selon leur durée existante (15 minutes maximum). Une reconnexion est demandée.
Le mode démonstration n’enregistre aucune modification de compte. Le fichier
`.env` de bootstrap n’est pas modifié : il sert à créer le compte initial.
