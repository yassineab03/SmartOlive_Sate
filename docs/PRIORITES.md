# Ordre de préparation

Sur la branche orchard : contrats v1, auth-service, infrastructure et consultation
des parcelles/historiques sont implémentés. Import réel vérifié sur le poste de
Yassine ; aucune affectation de propriétaire n'est déduite des données.
Les prochaines intégrations concernent la gateway (Amine) et Next.js (Soufiane),
en utilisant `docs/contracts/` avant de brancher la prévision.

| Priorité | Travail | Condition de fin |
|---|---|---|
| 1 | Publier la migration et protéger main/dev | PR revue, CI verte et branches protégées |
| 2 | Partager les artefacts et tester un clone neuf | Deux notebooks vérifiés sur un autre poste |
| 3 | Définir les contrats API et les responsabilités | Entrées, sorties, erreurs et propriétaires des données explicites |
| 4 | Préparer PostgreSQL/PostGIS et les bases propres aux services en Docker | Volumes, healthchecks et identifiants isolés testés |
| 5 | Initialiser auth-service avec Spring Security, puis les autres applications et leurs Dockerfiles | Connexion et validation des JWT testées ; builds reproductibles |
| 6 | Composer les services | Parcours connexion → parcelle → historique → prévision testé |
| 7 | Compléter CI et observabilité | Tests des applications, logs et gestion des erreurs |
| 8 | Ajouter l'asynchrone si justifié | Traitement long mesuré, suivi des jobs et reprises fiables |

Yassine peut prendre le dépôt, les conventions et l'infrastructure commune.
Le développement frontend et backend peut ensuite avancer en parallèle dans
l'équipe à partir des contrats convenus. L'intégration du modèle doit respecter
exactement les caractéristiques, le prétraitement et la version d'artefact.
