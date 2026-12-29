# Gestion des utilisateurs et des accès aux parcelles

Cette fonctionnalité est disponible dans **Espace administrateur** avec un compte
ADMIN connecté en mode réel. Les comptes FARMER et AGRONOMIST ne peuvent pas
utiliser ses API, même en appelant directement les adresses.

## Créer et rechercher un compte

1. Ouvrir **Utilisateurs**.
2. Rechercher par nom/email ou filtrer par rôle. Les résultats sont paginés.
3. Dans **Créer un utilisateur**, saisir le nom, l’email, un mot de passe de
   12 à 128 caractères et le rôle.
4. Après création d’un exploitant ou d’un agronome, l’interface ouvre ses accès
   aux parcelles. Un administrateur possède déjà un accès global aux parcelles
   finalisées et n’a pas besoin d’affectations individuelles.

Les doublons d’email sont refusés. Le mot de passe initial doit être communiqué
par un canal privé ; il n’apparaît ni dans les listes ni dans les réponses de
création. Les rôles existants ne sont pas modifiables dans cet écran. La
désactivation et la suppression de comptes ne font pas partie de cette livraison.

## Affecter et retirer des parcelles

1. Dans la liste, cliquer sur **Gérer les parcelles** du compte concerné.
2. Consulter **Parcelles affectées** et rechercher une parcelle par nom,
   identifiant source ou région dans **Ajouter une parcelle**.
3. Cliquer sur **Affecter**. La liste est rechargée après confirmation du serveur.
4. Pour un retrait, cliquer sur **Retirer l’accès**, puis **Confirmer le retrait**.
   **Annuler** conserve l’affectation.

Le retrait ne supprime ni la parcelle, ni ses observations, ni les résultats
enregistrés. Les prochaines requêtes métier de l’utilisateur ne peuvent plus
consulter ces données. Les deux rôles FARMER et AGRONOMIST suivent les mêmes
règles d’affectation. Une parcelle peut être partagée entre plusieurs comptes.

Un compte inactif peut être sélectionné pour retirer ses accès existants, mais
aucune nouvelle affectation ne lui est accordée depuis le BFF.

## Interfaces et sécurité

| API | Responsabilité |
|---|---|
| GET /api/auth/users | Recherche et pagination des comptes, filtre de rôle |
| GET /api/auth/users/{id} | Résumé et état d’un compte |
| POST /api/auth/users | Création d’un compte |
| GET /api/admin/parcels | Résumés de parcelles finalisées, recherche et filtre assignedTo |
| PUT /api/admin/parcels/{id}/access/{userId} | Affectation idempotente |
| DELETE /api/admin/parcels/{id}/access/{userId} | Retrait idempotent |

Le navigateur utilise les routes BFF `/api/olivesmart/admin/**`. Le BFF vérifie
l’identité auprès d’Auth et conserve les JWT côté serveur. Les écritures exigent
l’origine exacte configurée, un corps JSON et des champs autorisés. Les UUID et
la pagination sont validés. La méthode PUT/DELETE est conservée lors d’un
renouvellement de session.

Auth vérifie l’état et le rôle actuels de l’administrateur avant de lister les
comptes. La Gateway et Orchard appliquent aussi leurs propres contrôles. Orchard
ne stocke que la référence UUID de l’utilisateur : aucun accès entre bases
privées n’est ajouté. Les changements d’affectation utilisent l’audit déjà présent.

## Validation

- Tests Java Auth : recherche/pagination, filtres littéraux, absence de secrets,
  rôle courant et compte désactivé.
- Tests Java Gateway/Orchard : routage, validation et interdiction aux autres rôles.
- Playwright : création, affectation, retrait confirmé/annulé, bureau/mobile,
  protection d’origine et renouvellement du JWT sur un PUT.
- `scripts/check_orchard_api.py` : recette HTTP avec PostgreSQL/PostGIS et des
  données synthétiques isolées, y compris listes ADMIN, filtre d’affectation et
  révocation immédiate. Elle nécessite les versions mises à jour des services.

Les contrats détaillés sont dans [Auth](../backend/auth-service/openapi.yaml)
et [Orchard](contracts/orchard.openapi.yaml). Cette fonctionnalité ne nécessite
ni nouvelle migration, ni modification des jeux scientifiques, ni entraînement.
