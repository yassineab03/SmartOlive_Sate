# SonarQube OliveSmart — analyses indépendantes

Cette préparation vise le SonarQube existant sur `http://127.0.0.1:9999`.
Depuis les conteneurs Jenkins/outils, l’adresse est
`http://host.docker.internal:9999`. Les projets, tokens, paramètres et
credentials des autres applications ne sont pas modifiés.

## Accès administrateur nécessaire

Dans `.runtime/sonar/admin.env`, compléter localement **une** des deux méthodes :

- `SONAR_ADMIN_TOKEN` : token utilisateur disposant des droits d’administration ;
- ou `SONAR_USERNAME` et `SONAR_PASSWORD` : compte administrateur SonarQube.

Ce compte est distinct du compte Jenkins. Ne pas copier de secret dans le chat,
Git, un argument de commande, une capture ou un journal. Le fichier est ignoré
par Git et protégé pour le compte Windows courant et SYSTEM. Le token
administrateur sert à cette configuration, jamais aux analyses du pipeline.

À la racine du dépôt, dans PowerShell :

```powershell
.\.venv\Scripts\python.exe .\scripts\configure_olivesmart_sonar.py
.\.venv\Scripts\python.exe .\scripts\configure_olivesmart_sonar.py --apply
```

La première commande vérifie l’authentification et le plan sans mutation serveur.
La seconde crée six projets privés et un token d’analyse par projet, expirant
dans 90 jours. Elle enregistre chacun comme **Secret text** dans Jenkins.
Une collision avec un projet/credential existant sans trace locale de cette
préparation arrête le script : aucun remplacement automatique n’est effectué.
Le rapport non secret est `.runtime/sonar/configuration-report.json`.
Les copies locales des nouveaux tokens permettent la reprise d’une création
interrompue ; elles restent privées et protégées dans `.runtime/sonar/`.
Ne pas les archiver. Leur rotation sera nécessaire avant expiration ; le script
ne remplace ni ne révoque automatiquement des credentials existants.

| Module | Projet SonarQube | Credential Jenkins |
| --- | --- | --- |
| Next.js | `olivesmart-frontend` | `olivesmart-sonar-frontend` |
| FastAPI / GRU | `olivesmart-inference-service` | `olivesmart-sonar-inference-service` |
| Gateway | `olivesmart-api-gateway` | `olivesmart-sonar-api-gateway` |
| Authentification | `olivesmart-auth-service` | `olivesmart-sonar-auth-service` |
| Parcelles | `olivesmart-orchard-service` | `olivesmart-sonar-orchard-service` |
| Analyses | `olivesmart-analysis-service` | `olivesmart-sonar-analysis-service` |

Chaque token est de type `PROJECT_ANALYSIS_TOKEN`. Aucun token global d’analyse
n’est créé. Le Quality Gate et les profils globaux existants restent inchangés :
les nouveaux projets héritent des valeurs par défaut du serveur.

## Intégration dans le futur pipeline parallèle

Compiler et tester les services Java avant leur analyse avec
`sh infra/jenkins/check-java.sh <module>` depuis la racine. Ce script utilise
l’installation Maven Linux vérifiée dans Jenkins, produit la couverture JaCoCo
et copie les bibliothèques dans `target/sonar-libraries` pour le scanner Java.
Le `Jenkinsfile` appelle automatiquement ces commandes. La commande d’analyse
s’exécute ensuite depuis la racine du checkout, avec `OLIVESMART_IMAGE_TAG` égal
au commit du build et le token du module correspondant :

```groovy
withCredentials([string(credentialsId: 'olivesmart-sonar-auth-service', variable: 'SONAR_TOKEN')]) {
    sh 'sh infra/sonar/scan.sh auth-service'
}
```

Remplacer le module et son credential pour les cinq autres analyses. Conserver
les chaînes Groovy entre apostrophes : Jenkins injecte le secret dans
l’environnement ; la valeur n’apparaît pas dans les arguments du scanner.
Le lanceur transmet uniquement le nom de la variable au conteneur.

Les six projets et les six dossiers `.scannerwork/<module>` sont indépendants.
Ils sont répartis dans six branches par composant sans partager le même rapport
scanner. `with-ci-slot.sh` limite l’ensemble des commandes de tests et d’analyse
à **deux exécutions simultanées** dans le workspace OliveSmart. Chaque branche
exécute les tests de son composant puis son scanner SonarQube.

Le scanner attend le résultat de son propre Quality Gate (`qualitygate.wait`),
avec un délai maximal de 600 secondes. Un gate refusé ou un délai dépassé
doit bloquer le déploiement. Cette méthode n’exige ni webhook SonarQube global,
ni modification de la configuration Sonar des jobs existants.

Les analyses ciblent les commits de `dev`. Aucun paramètre `sonar.branch.name`
ni analyse de PR n’est imposé : leur disponibilité dépend de l’édition du
serveur. Sur une édition sans branches multiples, le projet dédié représente
la ligne de développement analysée, même si sa branche Sonar porte le nom par défaut.

## Périmètre des rapports

Les six fichiers `.properties` incluent le code applicatif et les tests de leur
module. Les notebooks, datasets, poids GRU et secrets ne font pas partie des
sources analysées. Le rapport Python attendu est
`reports/inference-coverage.xml`, généré par exemple par :

```sh
sh infra/jenkins/run-tool.sh python python -m pytest ai/inference-service/tests \
  --cov=ai/inference-service/app --cov-report=xml:reports/inference-coverage.xml
```

Les tests Playwright ne fournissent pas automatiquement une couverture LCOV ;
aucune couverture front-end n’est annoncée sans rapport réel. Les rapports
Surefire Java sont référencés pour les tests ; les fichiers XML JaCoCo produits
par le pipeline sont utilisés séparément pour leur couverture. Aucun seuil
n’est abaissé pour contourner un Quality Gate.

## État de cette préparation

La configuration réelle a été effectuée et vérifiée le 27 décembre 2026 :

- Six projets privés présents, avec le Quality Gate hérité **Sonar way**.
- Six tokens de type `PROJECT_ANALYSIS_TOKEN`, chacun associé à son seul projet.
- Expiration des tokens actuels : **27 mars 2027** ; prévoir leur rotation avant cette date.
- Six credentials Jenkins **Secret text** enregistrés avec les identifiants du tableau.
- Les six credentials Jenkins préexistants ont été conservés.
- Les paramètres SonarQube globaux et les autres projets n’ont pas été modifiés.

Le rapport local est `.runtime/sonar/configuration-report.json`. Les analyses de
code, les résultats des Quality Gates et le déploiement restent à exécuter dans
le futur pipeline. La présence d’un Quality Gate associé ne signifie pas que
le code a déjà passé ce gate. Le token utilisateur administrateur de préparation
ne doit pas être injecté dans les analyses ; seuls les six tokens limités aux
projets sont utilisés par le pipeline.

Référence : [tokens SonarQube](https://docs.sonarsource.com/sonarqube-server/2025.4/user-guide/managing-tokens).
