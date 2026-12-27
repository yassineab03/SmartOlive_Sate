# Paramètres de déploiement Jenkins OliveSmart

Le déploiement réutilisera le projet Compose `olivesmart`, ses ports locaux,
le volume PostgreSQL `olivesmart_postgres_data` et les clés `olivesmart_auth_keys`.
Les mots de passe des bases existantes sont conservés. Cette préparation ne
démarre, ne recrée et ne supprime aucun service applicatif.

## Préparation sur Windows

Depuis la racine du dépôt, dans PowerShell :

```powershell
cd C:\Users\ASUS\Desktop\emsi2\MICROSERVICES\SmartOlive_Sate
.\.venv\Scripts\python.exe .\scripts\prepare_jenkins_deployment.py
.\.venv\Scripts\python.exe .\scripts\check_jenkins_deployment.py
```

Le premier script lit le `.env` local, vérifie les sommes SHA-256 du package GRU,
crée des volumes versionnés appartenant à OliveSmart et génère :

- `.runtime/deploy/olivesmart.env` : fichier privé à enregistrer dans Jenkins ;
- `.runtime/deploy/deployment-manifest.json` : noms de volumes et résultats de validation.

Le fichier privé est ignoré par Git et son accès Windows est limité au compte
courant et à SYSTEM. Ne pas l’afficher, l’archiver ou le joindre à une PR.
Les volumes de modèle/scripts déjà présents sont vérifiés, jamais écrasés.

Le second script valide la configuration depuis le conteneur Jenkins dans un
workspace temporaire, teste les montages des scripts PostgreSQL puis charge le
véritable GRU depuis son volume en lecture seule. Sa prévision de contrôle utilise
des entrées synthétiques : ce contrôle ne mesure pas la qualité scientifique.
Les fichiers temporaires, notamment la copie privée du `.env`, sont supprimés.

## Credential Jenkins

Le credential suivant est enregistré dans Jenkins et sa présence a été vérifiée
par l’API authentifiée :

| Champ | Valeur |
| --- | --- |
| Kind | Secret file |
| ID | `olivesmart-env` |
| Description | Paramètres du déploiement local OliveSmart |
| File | `.runtime/deploy/olivesmart.env` |

Les cinq credentials préexistants ont été conservés. Ne pas créer de doublon ni
modifier ceux des autres projets. Le compte administrateur Jenkins est distinct
du compte administrateur de l’application OliveSmart. Si les paramètres locaux
changent, mettre à jour uniquement le fichier associé à `olivesmart-env`.

Le dépôt GitHub public et les images construites sur le moteur Docker local ne
nécessitent pas de nouveau credential GitHub ou registry pour ce déploiement.
Les tokens SonarQube seront créés séparément à l’étape dédiée à SonarQube.

## Utilisation future dans Jenkins

À la racine du checkout Linux, sans afficher le fichier :

```groovy
withCredentials([file(credentialsId: 'olivesmart-env', variable: 'ENV_FILE')]) {
    sh 'sh deploy/validate.sh'
}
```

Le binding doit être fait hors d’un `dir(...)` et hors de tout archivage de fichiers.
Exécuter les étapes avec secrets uniquement sur un agent de confiance.
Référence : [credentials Jenkins](https://www.jenkins.io/doc/book/using/using-credentials/).

## Volumes et images

`compose.deploy.yaml` s’applique après `compose.yaml` et `compose.full.yaml`.
Il remplace les bind mounts de scripts et de modèle par des volumes externes :
aucun chemin Windows ou workspace Jenkins n’est requis au démarrage des services.
Les volumes du modèle et des scripts sont nommés d’après leur contenu et montés
en lecture seule. Les données PostgreSQL et clés existantes sont conservées.

Les six images applicatives devront être construites à l’étape images du pipeline,
avec `OLIVESMART_IMAGE_TAG` égal au commit effectivement construit. La valeur
initiale générée indique seulement la révision de préparation : les images de ce
tag ne sont pas déclarées construites ou déployées par ces scripts.
Les services de déploiement utilisent des images préconstruites, sans `build`,
avec `pull_policy: never`. La validation statique ne prouve pas leur existence.

Utiliser Docker Compose compatible avec `!reset`, `!override` et `volume.subpath` ;
les versions vérifiées ici sont 5.5.1 côté Windows et 5.6.0 dans Jenkins.
Référence : [fusion des fichiers Compose](https://docs.docker.com/reference/compose-file/merge).

## État vérifié

- Fichier de paramètres privé préparé ; aucune valeur sensible affichée.
- Configuration Compose validée localement et depuis Jenkins ; aucun bind mount restant.
- Montages des scripts PostgreSQL et syntaxe shell vérifiés depuis Jenkins.
- Véritable modèle GRU chargé depuis le volume ; prévision synthétique déterministe.
- Volume du modèle vérifié en lecture seule.
- Credential `olivesmart-env` enregistré et vérifié ; les credentials existants sont conservés.
- Aucun déploiement applicatif effectué.

Ne jamais supprimer les volumes existants ni changer leurs noms pour effectuer
un déploiement sur les données actuelles. Cette procédure concerne la reprise de
l’installation existante, pas l’initialisation d’une base vide.
