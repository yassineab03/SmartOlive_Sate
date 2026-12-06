# Réorganisation du 6 décembre 2026

La recherche a été déplacée de la racine vers `ai/research/`, en conservant
ses dossiers frères `tools`, `data`, `outputs`, `output`, `archives` et `tmp`.
Les scripts utilisant leur emplacement pour résoudre la racine conservent ainsi
leur organisation interne. L'environnement `.venv` reste à la racine du dépôt.

Avant toute adaptation, 4 108 fichiers déplacés ont été comparés par SHA-256 :
contenu identique après déplacement. Le manifeste de contrôle est conservé
localement dans `.migration/before.json`, exclu de Git.
Les données et les modèles n'ont pas été supprimés ni réentraînés.

Les notebooks utilisent désormais une recherche de `ai/research/` qui permet
de les ouvrir depuis la racine du dépôt ou depuis leur dossier. Le générateur
de notebooks applique la même adaptation pour ne pas réintroduire les anciens chemins.

Les caches Python et fichiers de configuration IDE cessent d'être suivis par Git,
tout en restant présents localement. Les fichiers scientifiques déjà suivis sont
conservés dans le suivi Git sous leur nouveau chemin. Les nouveaux artefacts
restent locaux et leur partage est décrit dans `DEMARRAGE_EQUIPE.md`.

Les dossiers frontend, backend et inference-service sont des emplacements
documentés. Ils ne constituent pas encore des services démarrables avec Docker.

## Contrôles après déplacement

Les deux notebooks ont été exécutés, dans l'ordre et chacun dans un nouveau
kernel, sans erreur et avec `RUN_TRAINING=False`. Le contrôle de leur passage
de données vérifie les empreintes, les fenêtres de six mois et l'isolation des
groupes spatiaux. Le test causal sur fixtures et le contrôle des sources passent.
Les chemins ont aussi été vérifiés depuis la racine et depuis `ai/research/`.

La vérification du dataset confirme 40 280 observations valides et la conservation
des 27 657 observations originales. Après ces contrôles, les 3 822 fichiers de
données, modèles et résultats présents dans le manifeste initial sont toujours
identiques octet par octet. Les sorties des notebooks sont les seuls résultats
d'exécution réactualisés. `RECHERCHE_ACTIVE.json` identifie les données actives.
