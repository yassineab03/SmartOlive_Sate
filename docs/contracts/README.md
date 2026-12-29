# Contrats communs OliveSmart — v1

Contrat initial pour Yassine (orchard), Amine (gateway) et Soufiane (Next.js).
Les changements incompatibles doivent être discutés et versionnés avant fusion.
Ce contrat ne signifie pas que la gateway ou le frontend sont déjà implémentés.

## Authentification et routage

- Contrat existant : `backend/auth-service/openapi.yaml`.
- JWT Bearer, signature RSA, `iss` = `AUTH_ISSUER`, `aud` = `olivesmart-api`.
- `sub` est l'UUID utilisateur ; `roles` contient ADMIN, AGRONOMIST ou FARMER.
- JWKS interne : `http://auth-service:8080/api/auth/.well-known/jwks.json`.
- Amine conserve les chemins `/api/auth/**`, `/api/parcels/**` et
  `/api/admin/**` lors du routage ; aucun retrait du préfixe `/api`.
- Chaque service valide aussi le jeton. Ne pas faire confiance à un en-tête userId.
- Next.js ne doit pas renouveler deux fois simultanément un même refresh token.
- L'intégration BFF/session frontend est à coordonner ; aucune règle CORS large
  n'est ajoutée au service métier. Les appels directs locaux servent aux tests.

## Parcelles et historique

| Route | Résultat |
|---|---|
| GET /api/parcels?page=0&size=20 | Parcelles visibles, pagination stable par sourceId |
| GET /api/parcels/{id} | Fiche et géométrie GeoJSON de la parcelle |
| GET /api/parcels/{id}/observations?year=2025 | Lignes mensuelles stockées pour l'année |

`page` commence à 0 ; `size` va de 1 à 100. Réponse liste : `items`, `page`,
`size`, `totalElements`, `totalPages`. Géométries GeoJSON MultiPolygon WGS84,
positions `[longitude, latitude]`. `id` est un UUID applicatif stable ;
`sourceId` conserve l'identifiant scientifique. `farmId` peut être null : une zone
géographique n'est pas assimilée à une exploitation ou à un propriétaire.

`availableYears` contient les années ayant au moins une observation acceptée.
Historique : `parcelId`, `year`, `items`, `validCount`. Chaque ligne contient
`month` (YYYY-MM), `accepted`, `status`, `ndvi`, `savi`, `red`, `nir`,
`validFraction`, `acquisitionDate`, `provider` et `source`.
Une mesure manquante reste null, jamais zéro ; aucune interpolation.
Une année sans ligne retourne `items: []`, `validCount: 0`.
L'interface conserve les trous de la série. Le NDVI n'est pas un diagnostic de stress.

## Droits

ADMIN consulte toutes les parcelles importées et finalisées et gère les imports
et affectations. AGRONOMIST et FARMER consultent uniquement les parcelles qui
leur sont explicitement affectées. Le rôle seul ne suffit pas.
Une parcelle inexistante ou non autorisée retourne la même erreur 404.
Les listes, compteurs, années et historiques suivent les mêmes restrictions.
Sans affectation, un utilisateur ordinaire reçoit une liste vide.

Les affectations référencent le `sub` d'un compte créé dans auth-service,
sans accès direct à sa base. L'administrateur doit fournir un UUID de compte
réel ; orchard ne possède pas de copie des comptes et ne peut pas vérifier leur
existence en interrogeant leurs tables privées.

## Administration

| Route | Usage ADMIN uniquement |
|---|---|
| GET /api/admin/parcels?page=0&size=20&q=&assignedTo={userId} | Résumés de parcelles finalisées ; recherche et filtre d’affectation facultatifs |
| PUT /api/admin/parcels/{id}/access/{userId} | Accorder un accès, idempotent, 204 |
| DELETE /api/admin/parcels/{id}/access/{userId} | Retirer l'accès, idempotent, 204 |
| GET /api/admin/parcels/{id}/access | Lire les affectations explicites |
| POST /api/admin/imports/parcels | Importer un lot de polygones (max. 500) |
| POST /api/admin/imports/observations | Importer un lot mensuel (max. 500) |
| POST /api/admin/imports/{kind}/{datasetKey}/complete | Finaliser si le nombre attendu est atteint |
| GET /api/admin/imports | Provenance, progression et compteurs |

`kind` : PARCELS ou OBSERVATIONS. Chaque lot fournit `datasetKey`, `fileName`,
`sha256`, `expectedRows` et `items`. Même clé et même contenu : aucune duplication.
Même clé avec une autre empreinte ou même donnée avec un contenu différent :
409, sans écrasement silencieux. Un lot est atomique ; les lots antérieurs restent
conservés en cas d'interruption. Une relance reprend sans duplication.
Les données d'une source ne deviennent visibles qu'après finalisation.
L'empreinte déclarée est celle calculée par le client d'import de confiance ; le
serveur n'ayant pas reçu le fichier original, elle n'est pas une preuve d'origine.

## Erreurs et exemples

Format : `{"code":"not_found","message":"Parcel not found"}`.
400 : requête invalide ; 401 : JWT invalide/absent ; 403 : rôle insuffisant ;
404 : parcelle invisible/inexistante ; 409 : conflit de provenance ;
503 : stockage indisponible. Ne pas afficher de détails SQL à l'utilisateur.

Voir `orchard.openapi.yaml` pour les types et contraintes. Les exemples dans
`examples/` sont explicitement fictifs et ne sont pas des résultats scientifiques.
