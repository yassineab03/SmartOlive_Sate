# Supervision locale OliveSmart

Cette configuration collecte les metriques des quatre services Spring Boot et du
service FastAPI. Elle ne lance aucun entrainement et ne modifie pas le modele GRU.
Grafana et Prometheus appartiennent au projet Compose **olivesmart-monitoring**.
Ils ne collectent ni Jenkins, ni SonarQube, ni les autres projets du poste.

## Demarrage depuis un clone

Executer les commandes PowerShell depuis la racine du depot :

```powershell
cd C:\Users\ASUS\Desktop\emsi2\MICROSERVICES\SmartOlive_Sate
.\scripts\setup-env.ps1       # Seulement si .env nexiste pas encore
.\scripts\setup-auth.ps1      # Seulement si la configuration auth manque
.\scripts\setup-monitoring.ps1
docker compose -f compose.yaml -f compose.full.yaml -f compose.metrics.yaml --profile full up -d --build --wait --wait-timeout 300
docker compose -f compose.monitoring.yaml up -d --wait --wait-timeout 180
python scripts/check_monitoring.py
```

Les donnees et le modele doivent etre prepares suivant le guide habituel du projet
avant le lancement de lapplication. Le script de supervision ne les importe pas.
Ne pas recreer la configuration privee dun environnement existant : conserver ses
mots de passe de bases, ses volumes et son modele.

Le projet applicatif doit sappeler `olivesmart` et son reseau `olivesmart_default`
doit exister avant de demarrer la supervision. Le frontend conserve son port 3000,
Jenkins son port 9090 ; aucune de leurs configurations nest changee.

Pour Jenkins, le raccordement est decrit dans [le guide de deploiement](JENKINS.md).
Le pipeline utilise `compose.metrics.deploy.yaml` pour les applications et
`compose.monitoring.deploy.yaml` pour la supervision. Ces variantes remplacent
les fichiers locaux par un credential dedie et des volumes Docker en lecture seule.
Avec `DEPLOY_TO_DEV=true`, les metriques restent activees apres chaque deploiement
et le job verifie la collecte avant de reussir. Avec `false`, il ne change aucun
conteneur de lapplication ou de la supervision. Lintegration passe par `dev` ;
aucune fusion dans `main` nest necessaire.

## Acces

- Prometheus : http://127.0.0.1:9091 ; page Targets : http://127.0.0.1:9091/targets.
- Grafana : http://127.0.0.1:3001 ; utilisateur `admin`.
- Mot de passe Grafana : fichier local `.runtime/monitoring/grafana-password.txt`.
- Tableau de bord : http://127.0.0.1:3001/d/olivesmart-overview/.

`setup-monitoring.ps1` genere des secrets aleatoires et conserve les valeurs
existantes. Ils ne sont jamais affiches par le script. Les fichiers sont ignores
par Git et proteges par les permissions du poste. Chaque membre genere ses propres
valeurs ; ne pas partager les fichiers de `.runtime/` ni les copier dans un commit.

## Protection des metriques

- Le profil Spring `monitoring` expose seulement `health,prometheus`.
- `GET /actuator/prometheus` utilise une chaine Spring Security prioritaire et
  un compte HTTP Basic `prometheus`, distinct des comptes utilisateurs et JWT.
- FastAPI active `GET /metrics` uniquement avec `METRICS_ENABLED=true` et le meme
  secret local de collecte. Sans configuration, la route reste absente.
- La collecte utilise le reseau interne Docker. Les ports publies 9091 et 3001
  sont lies exclusivement a `127.0.0.1`. Aucun port supplementaire nest publie.
- Le secret de collecte ne donne aucun acces aux API metier. Les controles JWT et
  les droits aux parcelles restent en place.
- Les libelles FastAPI utilisent les routes definies ou `unmatched`, jamais les
  URL brutes, les identifiants de parcelles, les utilisateurs ou les valeurs NDVI.
- HTTP Basic utilise le reseau local de developpement sans TLS entre conteneurs.
  Un deploiement distant devra proteger ce reseau avec TLS ou un reseau de confiance.

## Ce que mesure le tableau de bord

Le tableau provisionne comporte un filtre par microservice et 11 panneaux :
disponibilite de la collecte, requetes/seconde, latence HTTP p95, erreurs 5xx,
reponses 4xx, memoire JVM, memoire du processus Python, CPU Java, duree p95 du GRU,
calculs GRU par resultat et CPU Python.

Les calculs de taux ont besoin de plusieurs echantillons ; patienter une minute
apres le demarrage. Les courbes dinference restent vides tant quaucune prediction
nest demandee. Aucune donnee metier nest inventee. Lhistorique commence au premier
lancement de Prometheus, avec une retention maximale de 15 jours ou 1 Go.

`up=1` indique que le collecteur repond, pas que tous les parcours metier sont
valides. Le dashboard ne remplace pas les tests fonctionnels. Le temps du GRU ne
mesure pas sa precision scientifique. Les panneaux memoire/CPU mesurent les
processus applicatifs, pas les limites ni lutilisation globale des conteneurs.
Le frontend et PostgreSQL ne sont pas instrumentes dans cette premiere version.

Les volumes de Prometheus et Grafana conservent lhistorique et les comptes apres
une recreation de conteneur. Ne pas utiliser `down -v` pour un simple redemarrage.
Les tableaux et la source Prometheus sont provisionnes depuis Git et se modifient
dans `infra/monitoring/grafana/`, puis par PR vers `dev`.

## Verification

```powershell
docker compose -f compose.monitoring.yaml ps
python scripts/check_monitoring.py
```

Le controle verifie les six cibles (cinq services et Prometheus lui-meme), les
authentifications, linterdiction dutiliser le compte collecteur sur les API metier,
la source de donnees et le tableau de bord Grafana. Il ne lance aucune prediction
et ne cree aucun compte ni aucune donnee metier.

References : [Spring Boot Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html),
[configuration Prometheus](https://prometheus.io/docs/prometheus/latest/configuration/configuration/),
[provisionnement Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/).
