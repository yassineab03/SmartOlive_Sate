# Flux de travail Git

## Branches

- `main` : état stable destiné aux livraisons.
- `dev` : branche d'intégration de l'équipe.
- `codex/<tache>` : branche isolée créée depuis `dev`.

Exemple une fois la migration intégrée :

```powershell
git switch dev
git pull --ff-only origin dev
git switch -c codex/orchard-parcels
git add backend/orchard-service
git commit -m "Add parcel management"
git push -u origin codex/orchard-parcels
```

Ouvrir une PR vers `dev`, obtenir une revue et attendre les contrôles. Intégrer
les changements communs avant les changements qui en dépendent. Livrer par PR
de `dev` vers `main`. Ne pas pousser directement sur `main` ni réécrire l'historique partagé.

## État de la migration

La référence `ai-before-monorepo-20261206` conserve les sources IA juste avant
le déplacement. La branche `codex/monorepo-structure` porte la réorganisation.
`main` conserve son commit initial ; la branche locale `dev` part de la référence IA.
Le déplacement sera proposé à `dev` par PR après publication.

Pour publier depuis ce poste lorsque GitHub est accessible :

```powershell
git push -u origin dev
git push -u origin codex/monorepo-structure
git push origin ai-before-monorepo-20261206
```

Créer ensuite une PR `codex/monorepo-structure` vers `dev` et vérifier la CI.
La CI proposée compile les sources, valide les notebooks et teste l'isolation
temporelle sur des fixtures ; elle ne réentraîne pas les modèles ni ne lance Docker.

Dans les paramètres GitHub, protéger `main` et `dev` : PR, une approbation,
contrôle `research-checks`, interdiction des force-push. Ces protections sont
une configuration distante et ne sont pas appliquées par les fichiers locaux.
