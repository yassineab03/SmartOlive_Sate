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

L’activation du mode suivant est à coordonner avec Amine. Lancer le frontend avec ces variables côté serveur une fois les URL et la session validées.

| Variable | Valeur |
| --- | --- |
| `OLIVESMART_MODE` | `demo` par défaut. Passer à `gateway` pour activer les appels réels. |
| `OLIVESMART_GATEWAY_URL` | Origine de la gateway, sans chemin. Le BFF conserve les chemins `/api/auth/**` et `/api/parcels/**`. |
| `OLIVESMART_ORIGIN` | Origine exacte de l’interface côté navigateur, par exemple `http://127.0.0.1:3000` en local. Requise en mode `gateway`. En déploiement, utiliser l’origine HTTPS publique. |

Le BFF conserve les jetons en mémoire sur une instance Next.js. Le navigateur reçoit un identifiant de session dans un cookie `HttpOnly`, `SameSite=Lax`, avec `Secure` en HTTPS. Les écritures vérifient l’origine et exigent une requête JSON. Un renouvellement est partagé entre les requêtes concurrentes de la session. Le redémarrage de Next.js ferme les sessions locales. Plusieurs réplicas nécessitent un stockage de sessions et une sérialisation des renouvellements partagés.

Pour la recette réelle, Yassine doit confirmer les réponses de liste, de détail et d’historique ainsi que la disponibilité d’un compte avec une parcelle affectée. Vérifier la pagination, `availableYears`, les mois absents et le `404` commun aux parcelles absentes ou inaccessibles. Voir les [contrats communs](../docs/contracts/README.md) et le [contrat auth](../backend/auth-service/openapi.yaml).

## Vérifications

```powershell
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run build
npx.cmd playwright install chromium
npm.cmd test
```

Playwright couvre le bureau, le mobile et une passerelle HTTP de test. Pour utiliser Chrome installé sur la machine, définir `PLAYWRIGHT_CHROME_CHANNEL=chrome` dans l’environnement de test. Définir `OLIVESMART_SCREENSHOTS=1` pour régénérer les captures dans [docs/screenshots](docs/screenshots).

## Docker

Depuis la racine, démarrer le service `frontend` dans le projet Compose `olivesmart` :

```powershell
docker compose up -d --build --wait frontend
docker compose ps frontend
```

Ouvrir `http://127.0.0.1:3000`. La variable `FRONTEND_PORT` permet de choisir un autre port local. Le profil `frontend` garde le démarrage du frontend optionnel. En mode démo, le frontend fonctionne seul. Pour la recette avec les API réelles, renseigner l’adresse interne de la gateway dans `OLIVESMART_GATEWAY_URL` et l’origine publique du frontend dans `OLIVESMART_ORIGIN`, après validation avec l’équipe.
