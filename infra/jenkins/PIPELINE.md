# Pipeline Jenkins OliveSmart sur dev

Le job dédié est [olivesmart-dev](http://127.0.0.1:9090/job/olivesmart-dev/).
Il est actif sur `dev`. Sa première exécution, sur le commit `c437d6f`, a réussi
avec les six Quality Gates et sans déploiement. Les trois jobs préexistants sont
conservés sans modification de leur configuration.

## Configuration du job

| Paramètre | Valeur |
| --- | --- |
| Type | Pipeline |
| Definition | Pipeline script from SCM |
| SCM | Git |
| Repository | `https://github.com/yassineab03/SmartOlive_Sate.git` |
| Credentials Git | Aucun : dépôt public, lecture seule |
| Branch Specifier | `*/dev` |
| Refspec | `+refs/heads/dev:refs/remotes/origin/dev` |
| Clone | Non superficiel, sans tags, Honor refspec activé |
| Script Path | `Jenkinsfile` |
| Lightweight checkout | Désactivé pour respecter le refspec limité à dev |
| Agent | Nœud Linux existant `built-in` ; aucun usage de l’agent Clinilink Windows |
| Déclenchement | Manuel à cette étape ; aucun webhook ajouté |

La configuration initiale correspond à `infra/jenkins/job-dev.xml`. Ne pas
l’importer par-dessus un job existant : cette préparation crée uniquement
`olivesmart-dev`. L’URL publique éventuellement affichée par Jenkins provient
de ses réglages existants ; le pipeline ne change ni cette URL ni Ngrok.

## Enchaînement

1. Checkout SCM de `dev`, puis étape distincte de vérification du dépôt, de
   `origin/dev`, du commit et des outils. Si le déploiement est demandé,
   préparation de Buildx dans le seul workspace OliveSmart avant les tests ;
   voir [`BUILDX.md`](BUILDX.md).
2. Une branche graphique pour chacun des six composants. Chaque branche contient
   deux étapes successives : son build/tests, puis son analyse SonarQube et son
   Quality Gate. Les composants sont Frontend, Inférence, Gateway, Auth,
   Parcelles et Analyses.
3. Le Frontend exécute lint, typage, build Next.js et Playwright. L’Inférence
   exécute pytest avec couverture, les contrôles des notebooks sans entraînement,
   les garde-fous, les tests de concurrence et de préparation Buildx.
   Les quatre services Java exécutent
   Maven avec JUnit, JaCoCo et copie des dépendances pour SonarQube.
4. Après jonction des six branches, vérification des six Quality Gates réussis
   pour le commit exact du checkout. Chaque scanner reçoit uniquement son token
   de projet et attend le résultat du gate, jusqu’à 600 secondes.
5. Si `DEPLOY_TO_DEV=true`, construction séquentielle des six images, taguées
   avec ce commit, puis mise à jour du seul projet Compose `olivesmart`.

Les six branches partagent le checkout sur le même nœud Linux et écrivent dans
des dossiers distincts. `with-ci-slot.sh` utilise deux verrous `flock` dans
`.runtime/ci-slots` du seul workspace OliveSmart : au maximum deux commandes
de composants s’exécutent simultanément, les autres attendent. Chaque étape
relâche son créneau à sa fin, y compris en échec. Aucun plugin, exécuteur ou
paramètre global Jenkins n’est ajouté ou modifié pour cette limite.
Les images restent construites séquentiellement. Le job ne lance pas deux builds
en même temps et la reprise à partir d’un stage est désactivée.

## Vue graphique par composant

Le plugin **Pipeline Graph View** est déjà installé. Ouvrir un build, puis
**Pipeline Overview / Stages**, par exemple
[graphe du build #1](http://127.0.0.1:9090/job/olivesmart-dev/1/stages/).
Le graphe d’un build reflète le Jenkinsfile exécuté par ce build : la nouvelle
présentation apparaîtra dans un nouveau build après fusion de cette révision
dans `dev`. Les anciens builds conservent leur représentation initiale.

```mermaid
flowchart LR
    C[Checkout dev] --> O[Vérification des outils]
    O --> FT[Build et tests Frontend]
    O --> IT[Tests Inférence]
    O --> GT[Build et tests Gateway]
    O --> AT[Build et tests Auth]
    O --> PT[Build et tests Parcelles]
    O --> NT[Build et tests Analyses]
    FT --> FS[SonarQube Frontend] --> Q[Six Quality Gates du commit]
    IT --> IS[SonarQube Inférence] --> Q
    GT --> GS[SonarQube Gateway] --> Q
    AT --> AS[SonarQube Auth] --> Q
    PT --> PS[SonarQube Parcelles] --> Q
    NT --> NS[SonarQube Analyses] --> Q
    Q --> B[Images Docker si demandées] --> D[Déploiement si demandé]
```

`DEPLOY_TO_DEV` vaut **false par défaut** : le premier passage valide les tests
et SonarQube. Après lecture du Jenkinsfile par Jenkins, le paramètre est disponible
dans « Build with Parameters ». Il permet ensuite de demander la construction
des images et le déploiement après les mêmes contrôles obligatoires.

## Blocage du déploiement

Un test, un lint, un build ou une analyse en échec arrête le pipeline et annule
la branche parallèle associée. Un Quality Gate refusé ou un délai dépassé donne
un code non nul au scanner ; l’erreur n’est ni ignorée ni transformée en succès.

Après chaque scanner réussi, `infra/sonar/scan.sh` écrit un reçu par module dans
`reports/quality-gates/`, contenant le commit analysé. Les reçus précédents sont
supprimés au début du build et avant chaque analyse. `deploy/assert-gates.sh`
exige les six reçus du commit courant, identique à `origin/dev`. Ce contrôle est
répété avant la construction des images et avant le déploiement.

Ces reçus sont un contrôle de cohérence du pipeline dans un workspace de confiance,
pas une attestation cryptographique contre une modification malveillante du
Jenkinsfile. Les secrets doivent être accessibles uniquement aux builds `dev`
de confiance ; ce pipeline refuse les builds de PR et les autres branches.

## Déploiement local

Le Secret file `olivesmart-env` n’est injecté que pendant le stage de déploiement.
Les six images doivent déjà exister avec le tag du commit ; aucun build ni pull
n’est autorisé pendant le `compose up`. Le projet Compose et le préfixe des
images sont fixés à `olivesmart`.

La supervision fait partie des prochains déploiements de ce Jenkinsfile :
voir [le raccordement Prometheus/Grafana](../monitoring/JENKINS.md).
Le credential `olivesmart-monitoring-env` complète `olivesmart-env` sans le modifier.
Une préparation après les six gates valide les configurations, puis les images
applicatives sont construites. Les mises à jour conservent les volumes existants.

`deploy/up.sh` valide Compose avec l’overlay de métriques, contrôle les images et attend les healthchecks
des sept services. Il conserve les volumes PostgreSQL et clés existants,
utilise les volumes GRU/scripts préparés et ne lance jamais `down`, `prune`,
de suppression de volumes ou de suppression des conteneurs orphelins.
Le stage suivant met à jour Prometheus et Grafana dans leur projet dédié puis
contrôle la collecte des cinq services, la source et le tableau de bord Grafana.
Il est ignoré lorsque `DEPLOY_TO_DEV=false`, comme le déploiement applicatif.

L’échec d’un healthcheck fait échouer le job. Une mise à jour Compose n’est pas
atomique : certains services peuvent déjà avoir été remplacés avant l’échec.
Aucun rollback ni aucune réinitialisation automatique de la base n’est effectué.
Les migrations doivent donc rester compatibles avec les données existantes.
Le contrôle de santé ne remplace pas une recette métier avec données réelles.

## Credentials et rapports

Les six Secret text sont `olivesmart-sonar-<module>` ; voir
[`../sonar/README.md`](../sonar/README.md) pour leurs noms et dates d’expiration.
Le token administrateur de préparation n’est jamais utilisé par le pipeline.
Les secrets sont injectés par environnement et ne sont pas interpolés en Groovy
dans les commandes. Aucun `.env`, token, clé, poids GRU, dossier `@tmp` ou
`.runtime` n’est archivé.

Jenkins collecte les rapports JUnit et archive uniquement les fichiers XML de
couverture et les reçus des Quality Gates. Le front possède des tests Playwright,
mais aucune couverture LCOV n’est annoncée sans mesure dédiée. Les seuils Sonar
restent inchangés : un gate rouge devra être corrigé dans le code/tests.

## Mise en service restante

- Faire relire puis fusionner la branche de travail vers **dev uniquement**.
- Vérifier que `Jenkinsfile` et ses scripts sont présents sur `dev`.
- Lancer un nouveau build de `olivesmart-dev` sans déploiement pour voir les six branches.
- Corriger les éventuels résultats SonarQube réels avant un build avec déploiement.
- Configurer les déclenchements GitHub/Ngrok à l’étape dédiée, sans changer les autres jobs.

La validation déclarative de cette nouvelle présentation ne remplace pas son
exécution. Les contrôles ciblés s’exécutent dans un workspace temporaire distinct
et ne lancent pas ce job. Le build #1 a validé la présentation précédente avec
six Quality Gates ; aucun déploiement applicatif n’a encore été demandé.

## Vérifications de préparation réalisées

- Jenkins a accepté le Jenkinsfile final via son validateur déclaratif.
- 19 tests Playwright, 29 tests Python, 92 tests Gateway, 17 tests Auth,
  10 tests Orchard et 33 tests Analysis passent.
- Les 7 tests d’injection d’échecs des garde-fous passent, soit **207 tests**
  au total avec les tests des composants.
- Les quatre commandes Maven ont produit les rapports XML JaCoCo attendus.
- La fixture HTTP des tests Analysis laisse davantage de marge aux requêtes
  normales sous couverture ; les cas de timeout gardent leur délai court et
  les assertions métier restent identiques. Les délais de production sont inchangés.
- Les scripts shell passent leur contrôle de syntaxe Linux.
- La nouvelle présentation à six branches passe le validateur déclaratif Jenkins.
  Cinq tests Linux vérifient la limite réelle à deux commandes, la propagation
  des échecs et la libération des créneaux ; les sept garde-fous passent également.
- Les trois configurations de jobs Jenkins préexistants ont été comparées
  avant/après la création de l’item OliveSmart : elles sont inchangées.

La nouvelle disposition graphique reste à exécuter après intégration dans
`dev`. Le build #1 a déjà validé les tests et les six analyses réelles avec
l’ancienne disposition. La construction des images et le déploiement restent
désactivés par défaut.

Références : [syntaxe Pipeline Jenkins](https://www.jenkins.io/doc/book/pipeline/syntax/),
[collecte des tests et builds instables](https://www.jenkins.io/doc/pipeline/tour/tests-and-artifacts/).
