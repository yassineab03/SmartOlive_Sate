# Buildx isolé pour OliveSmart

Le build Jenkins #4 a passé les tests et les six Quality Gates, puis a échoué
sur la Gateway : `the --mount option requires BuildKit`. Le client Docker Linux
ne trouvait pas Buildx et utilisait son ancien constructeur. Le téléchargement
de Chrome dans le journal avait réussi.

## Installation propre au workspace

Quand `DEPLOY_TO_DEV=true`, le stage **Préparer Buildx OliveSmart** appelle
`infra/jenkins/prepare-buildx.sh` avant les tests des composants. Le binaire est
installé dans `$WORKSPACE/.runtime/docker-buildx/cli-plugins/docker-buildx`.

La version est figée à **v0.39.1**. Chaque installation et réutilisation vérifie
le SHA-256 fixé dans le script, issu des assets de la release Docker officielle :

| Architecture | SHA-256 |
| --- | --- |
| linux-amd64 | `903090816da68f8bc1a2ff5346dd163a5adacfce4548d003c75df42cd47a9bf4` |
| linux-arm64 | `05c88e0f9152825e609a1cdb391faf14d5f94d23d071eaecb87bae69d98da8b8` |

Le téléchargement se fait en HTTPS vers un fichier temporaire. Le binaire n’est
déplacé à sa destination qu’après vérification. Une erreur réseau, un checksum
incorrect, une architecture inconnue ou un chemin symbolique non prévu arrête
la préparation. Un binaire en cache dont le checksum est incorrect n’est pas
exécuté ni remplacé automatiquement.

Le script ne modifie pas `~/.docker`, les plugins globaux, les credentials, les
exécuteurs, les autres jobs ou le moteur Docker. Le dossier local ne récupère
pas les credentials Docker d’autres projets. Les images de base sont publiques.

## Construction des images

Après les six Quality Gates du commit, `build-images.sh` vérifie à nouveau
l’installation locale avec `prepare-buildx.sh --check`, puis appelle :

```sh
BUILDX_CONFIG="$WORKSPACE/.runtime/docker-buildx/buildx" \
  "$OLIVESMART_DOCKER_CLI" --config "$WORKSPACE/.runtime/docker-buildx" \
  buildx build --builder default --load --progress plain \
  --tag "olivesmart-<module>:$OLIVESMART_IMAGE_TAG" <contexte>
```

`--config` sélectionne le plugin du workspace. `--builder default` utilise le
BuildKit du moteur existant ; aucun builder partagé n’est créé ou sélectionné
par `buildx use`. `--load` rend les images disponibles pour Compose sur le moteur
local, sans publication dans un registre. `BUILDX_CONFIG` garde également l’état
et l’historique du builder dans ce workspace, même si une variable de ce nom
était définie ailleurs. Les constructions restent séquentielles.

Les quatre Dockerfiles Java nomment leur cache Maven `olivesmart-maven`, avec
`sharing=locked`, pour ne pas réutiliser le nom générique `/root/.m2` des caches
d’autres projets. Le déploiement continue d’utiliser le client Compose existant
avec sa configuration habituelle. Les contrôles de commit et de Quality Gate,
les volumes existants et le paramètre de déploiement restent obligatoires.

## Contrôles

Les huit tests `scripts/test_buildx_setup.py` utilisent des commandes synthétiques
pour vérifier les échecs réseau/checksum, le mode `--check`, la conservation de
la configuration d’un autre projet, les arguments des six constructions et le
blocage avant construction lorsqu’un gate manque. Ils ne téléchargent ni
n’exécutent un véritable Buildx.

La vérification d’intégration télécharge et vérifie séparément le vrai binaire,
construit l’image Gateway avec son `RUN --mount`, puis vérifie son chargement sur
le moteur et la conservation de la configuration Docker partagée et des jobs.
Cette intégration a réussi : le vrai Buildx v0.39.1 a été vérifié, l’image Gateway
a été construite avec ses 92 tests Maven et chargée localement. Les fichiers de
configuration Docker partagée et les configurations des jobs sont restés
inchangés ; Buildx n’est toujours pas installé globalement. Le contrôle ne
déploie pas l’application. Les résultats sont conservés localement dans
`.runtime/jenkins-buildx-validation/` et ne sont pas publiés avec les secrets.

Références : [release officielle Buildx](https://github.com/docker/buildx/releases/tag/v0.39.1),
[installation manuelle](https://github.com/docker/buildx#manual-download),
[variables Buildx](https://docs.docker.com/build/building/variables/).
