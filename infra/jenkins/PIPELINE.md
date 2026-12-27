# Pipeline Jenkins OliveSmart sur dev

Le job dédié est [olivesmart-dev](http://127.0.0.1:9090/job/olivesmart-dev/).
Il est créé, configuré et **désactivé** en attendant la fusion des nouveaux
fichiers dans `dev`. Aucun build de ce job n’a été lancé pendant cette préparation.
Les trois jobs préexistants sont conservés sans modification de leur configuration.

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

1. Checkout SCM puis vérification du dépôt, de `origin/dev`, du commit et des outils.
2. Tests Web et Python en parallèle : lint, typage, build Next.js, Playwright
   bureau/mobile/passerelle simulée, pytest et couverture Python. Contrôle des deux
   notebooks sans entraînement et tests des garde-fous de déploiement.
3. Tests Java par groupes de deux : Gateway/Auth, puis Orchard/Analysis.
   Maven produit les rapports JUnit, la couverture JaCoCo et les dépendances
   nécessaires au scanner Java. Chaque service utilise son propre cache Maven
   dans le workspace OliveSmart.
4. Analyses SonarQube par groupes de deux : Web/IA, Gateway/Auth, Orchard/Analysis.
   Chaque analyse reçoit uniquement son token de projet et attend le résultat
   de son Quality Gate, jusqu’à 600 secondes.
5. Vérification des six résultats réussis pour le commit exact du checkout.
6. Si `DEPLOY_TO_DEV=true`, construction séquentielle des six images, taguées
   avec ce commit, puis mise à jour du seul projet Compose `olivesmart`.

Les groupes parallèles partagent le checkout sur le même nœud Linux et écrivent
dans des dossiers distincts. Au maximum deux commandes de composants sont
exécutées simultanément. Les images sont construites séquentiellement pour
limiter la charge de la machine actuelle. Le job ne lance pas deux builds en
même temps et la reprise à partir d’un stage est désactivée.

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

`deploy/up.sh` valide Compose, contrôle les images et attend les healthchecks
des sept services. Il conserve les volumes PostgreSQL et clés existants,
utilise les volumes GRU/scripts préparés et ne lance jamais `down`, `prune`,
de suppression de volumes ou de suppression des conteneurs orphelins.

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
- Activer seulement `olivesmart-dev` et lancer une première validation sans déploiement.
- Corriger les éventuels résultats SonarQube réels avant un build avec déploiement.
- Configurer les déclenchements GitHub/Ngrok à l’étape dédiée, sans changer les autres jobs.

La validation déclarative d’un Jenkinsfile ne prouve pas qu’une analyse SonarQube
ou un déploiement réel a déjà réussi. Les contrôles de préparation s’exécutent
dans un workspace temporaire distinct et ne lancent pas ce job.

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
- Les trois configurations de jobs Jenkins préexistants ont été comparées
  avant/après la création de l’item OliveSmart : elles sont inchangées.

Ces résultats valident les commandes de composants et les garde-fous. Le job
complet, les analyses SonarQube réelles, la construction des images et le
déploiement restent à exécuter après intégration des fichiers dans `dev`.

Références : [syntaxe Pipeline Jenkins](https://www.jenkins.io/doc/book/pipeline/syntax/),
[collecte des tests et builds instables](https://www.jenkins.io/doc/pipeline/tour/tests-and-artifacts/).
