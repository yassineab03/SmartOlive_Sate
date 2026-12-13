# Flux de travail Git

## Branches

- `main` : état stable destiné aux livraisons.
- `dev` : branche d'intégration de l'équipe.
- `feature/<tache>` : branche isolée créée depuis `dev`.

Exemple une fois la migration intégrée :

```powershell
git switch dev
git pull --ff-only origin dev
git switch -c feature/orchard-parcels
git add backend/orchard-service
git commit -m "Add parcel management"
git push -u origin feature/orchard-parcels
```

Ouvrir une PR vers `dev`, obtenir une revue et attendre les contrôles. Intégrer
les changements communs avant les changements qui en dépendent. Livrer par PR
de `dev` vers `main`. Ne pas pousser directement sur `main` ni réécrire l'historique partagé.

## État de la migration

La référence `ai-before-monorepo-20261206` conserve les sources IA juste avant
le déplacement. La réorganisation a été fusionnée ; l'adoption de Spring Security
est intégrée à `dev`. La branche de migration a été supprimée sur GitHub.

L'infrastructure Docker et auth-service sont intégrés à `dev`.
Les parcelles, contrats et imports sont
proposés depuis `feature/orchard-history` vers `dev`.
La CI compile les sources, valide les notebooks, teste l'isolation temporelle sur
fixtures et lance les contrôles Docker des bases. Elle ne réentraîne pas les modèles.

Dans les paramètres GitHub, protéger `main` et `dev` : PR, une approbation,
contrôles `research-checks`, `database-checks`, `auth-checks` et `orchard-checks`, interdiction des force-push. Ces protections sont
une configuration distante et ne sont pas appliquées par les fichiers locaux.
