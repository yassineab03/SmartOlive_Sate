# Validation d'analysis-service

## Résultat

Service implémenté, construit et démarré dans Docker sur `127.0.0.1:8083`.
La migration Flyway a créé les tables dans la base analysis avec son compte dédié.
Les sept services du projet restent sains.

## Tests autonomes

33 tests Maven réussis, zéro échec/erreur/ignoré :

- 26 tests de service avec vrais serveurs HTTP simulés et repository de test :
  fenêtre de six mois sur deux années, provenance, mesures manquantes/rejetées,
  doublons, dates d'acquisition incompatibles, réponses FastAPI incohérentes,
  timeouts/pannes, replay et concurrence, retrait des accès et absence d'inférence sur GET.
- 6 tests contrôleur : authentification, rôles, pagination, format de requête et
  utilisateur dérivé du JWT.
- 1 test JWT avec JWKS et clés éphémères : signature et claims valides/invalides.

Le repository est simulé dans les tests autonomes ; la recette PostgreSQL réelle
ci-dessous vérifie séparément migration, persistance et unicité concurrente.
Journal complet local : `.runtime/analysis-build.log`.

## Recette réelle

Exécution de `backend/analysis-service/tools/check_analysis_api.py` contre les
services Auth, Orchard, FastAPI et PostgreSQL réels :

- Authentification de trois comptes temporaires (deux FARMER et un AGRONOMIST).
- Affectation explicite d'une parcelle existante uniquement aux comptes de recette concernés.
- Sélection des observations réelles d'août 2024 à janvier 2025 ; cible février 2025.
- Calcul via Analysis, enregistrement des six entrées, provenance et versions.
- Modèle : `sentinel_enriched_active_20261205-GRU_50-023da3b13129`.
- Écart absolu Analysis/FastAPI sur la même entrée : **0.0**.
- Rejeu de la même clé : même résultat ; autre cible avec même clé : 409.
- Quatre appels concurrents : **1 ligne persistée**, même identifiant retourné.
- Consultation pour un utilisateur affecté ; refus 404 pour l'utilisateur non affecté.
- Révocation : GET détail/liste et replay POST deviennent inaccessibles.
- Pagination et données insuffisantes contrôlées par HTTP.
- Redémarrage d'analysis-service : entrée, valeur et identité conservées en PostgreSQL.
- Nettoyage des seules prévisions, affectations, audits et comptes temporaires créés.
  Les historiques scientifiques et les volumes n'ont pas été supprimés.

Preuve locale : `.runtime/analysis-recipe.json`.

## Autres contrôles

- Contrat OpenAPI 3.1 et exemples synthétiques validés.
- Contrôles existants de structure et contrats Orchard réussis.
- `docker compose --env-file .env.example --profile analysis config --quiet` réussi.
- `docker buildx build --check backend/analysis-service` réussi sans avertissement.
- Pas de modification des sources de recherche, de la gateway ni du frontend.
- `.env` reste inchangé ; options non secrètes ajoutées uniquement dans `.env.example`.
- Workflow CI ajouté pour tests Maven et validation des contrats/Dockerfile ;
  son exécution sur GitHub n'est pas revendiquée avant publication.

## Choix et limites

Idempotence de stockage par (requested_by,request_id), pas de garantie d'appel
FastAPI exactement une fois : les demandes simultanées peuvent calculer plusieurs
fois avant l'INSERT unique. Une nouvelle clé conserve un nouveau résultat historique.
Pas de transaction de base gardée ouverte pendant les appels HTTP.

L'accès Orchard est vérifié à chaque opération et à nouveau après une inférence.
Cela limite la fenêtre de révocation sans établir de transaction distribuée avec
Orchard. Les utilisateurs actuellement affectés à la même parcelle partagent la
consultation de son historique de prévisions. La santé du service ne garantit
pas la disponibilité instantanée des amonts ; leurs erreurs sont explicites.

Prévision NDVI à un mois uniquement, sans diagnostic agronomique ni intervalle
de confiance inventé. Les mesures absentes ne sont pas interpolées.

## Suite

La gateway et l'interface ne sont volontairement pas modifiées ici. Ajouter les
routes forecasts à la gateway, puis le calcul/affichage dans Next.js, et tester
le parcours complet depuis le navigateur. Aucun commit ou push n'a été créé.
