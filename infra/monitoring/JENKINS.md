# Supervision conservee par le deploiement Jenkins

Le job `olivesmart-dev` garde les six branches paralleles de build/tests/SonarQube
et le blocage sur les six Quality Gates du commit exact de `origin/dev`.
`DEPLOY_TO_DEV` reste **false par defaut**. Aucun nouveau job nest cree.

Avec `DEPLOY_TO_DEV=true`, apres les gates :

1. Preparer le bundle public des configurations Prometheus/Grafana depuis le
   checkout, dans un volume Docker versionne par son empreinte de contenu.
2. Verifier les volumes et images de supervision existants, les ports locaux,
   labsence de bind du workspace Jenkins et la configuration avec `promtool`.
3. Construire les six images applicatives du commit valide.
4. Demarrer les sept conteneurs applicatifs avec `compose.metrics.deploy.yaml`.
   Le profil Java `monitoring` et les metriques FastAPI restent donc actifs.
5. Mettre a jour uniquement `prometheus` et `grafana` du projet
   `olivesmart-monitoring`, puis attendre leurs healthchecks.
6. Depuis le reseau de supervision, verifier les six cibles UP, la source de
   donnees et le tableau de bord Grafana. Tout echec rend le build rouge.

Aucun build/pull nest lance dans les commandes `up`. Aucune commande `down`,
`prune`, suppression de volumes ou suppression des orphelins nest ajoutee.
Un deploiement Compose nest pas atomique : si la verification finale echoue,
lapplication peut deja avoir ete mise a jour. Aucun rollback automatique nest fait.

## Credentials et volumes

Le credential `olivesmart-env` existant reste inchange. Le nouveau Secret file
`olivesmart-monitoring-env` contient le secret collecteur, le mot de passe Grafana
existant pour la verification et le nom du volume prive. Il est injecte uniquement
dans les stages de preparation/deploiement demandes, jamais pendant les analyses.
Les commandes Groovy transmettent des noms de variables, jamais les valeurs.

La preparation administrative, depuis la racine du depot sur le poste autorise :

```powershell
.\scripts\setup-monitoring.ps1
.\.venv\Scripts\python.exe scripts/prepare_monitoring_jenkins.py
.\.venv\Scripts\python.exe scripts/prepare_monitoring_jenkins.py --apply
.\.venv\Scripts\python.exe scripts/check_monitoring_jenkins.py
```

La premiere commande reutilise les secrets existants. La preparation Jenkins
refuse de remplacer un credential deja present sans son propre enregistrement.
Elle compare le contenu de son seul nouveau credential par empreinte, sans
afficher son contenu. Les fichiers prives restent sous `.runtime/monitoring-jenkins/`,
ignores par Git et non archives. Elle ne modifie aucun job ni autre credential.
Les images `olivesmart-ci-python:1`, `prom/prometheus:v3.17.0` et
`grafana/grafana:13.4.1` doivent etre preparees sur ce moteur Docker avant deployment.
Une image manquante bloque la preparation avant toute mise a jour applicative.

Les volumes de donnees existants sont conserves en tant que volumes externes :

- `olivesmart-monitoring_prometheus_data` : historique Prometheus.
- `olivesmart-monitoring_grafana_data` : comptes et reglages Grafana.

Les deux autres volumes sont propres a OliveSmart :

- `olivesmart_monitoring_config_<empreinte>` : configurations publiques et tableaux
  issus du checkout ; lecture seule, controle dintegrite avant utilisation.
- `olivesmart_monitoring_secrets_<empreinte>` : secrets existants avec permissions
  dediees aux utilisateurs Prometheus/Grafana ; lecture seule dans les conteneurs.

Il ny a aucun chemin Windows ou bind de workspace Jenkins dans le Compose de
deploiement. Les ports restent `127.0.0.1:9091` et `127.0.0.1:3001`. Le mot de
passe Grafana actuel est conserve. Les volumes PostgreSQL, cles JWT et modele GRU
ne sont pas modifies par ce raccordement.

## Verification et activation

`check_monitoring_jenkins.py` cree un workspace temporaire isole pour tester le
vrai moteur Docker depuis Jenkins, puis le supprime. Il prepare le bundle public,
valide les deux configurations et verifie la supervision deja en fonctionnement.
Il ne lance pas `olivesmart-dev` et ne deploie pas lapplication.

Les tests hors ligne sont `scripts/test_pipeline_guards.py` et
`scripts/test_monitoring_deployment.py`. Ils couvrent les gates absents/perimes,
le credential manquant, lechec de verification, les ports publics interdits,
les binds et volumes dautres projets, ainsi que lisolation du bundle public.

Pour activer ce Jenkinsfile dans le job SCM configure sur `*/dev`, integrer la
branche dediee par une PR vers **dev**. Le push sur dev lance la CI sans deploiement.
Apres validation, un build manuel avec `DEPLOY_TO_DEV=true` exerce le parcours
complet avec supervision. Aucun changement de `main` nest requis.

References : [credentials Jenkins](https://www.jenkins.io/doc/pipeline/steps/credentials-binding/),
[volumes Docker](https://docs.docker.com/engine/storage/volumes/).
