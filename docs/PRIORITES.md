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

## Mise à jour après intégration de l'inférence

Frontend et gateway sont fusionnés et testés. FastAPI dispose maintenant d'un
contrat OpenAPI, d'un export GRU versionné, de tests et d'un profil Compose
optionnel `inference`. Voir `ai/inference-service/README.md`.
Prochaine priorité : analysis-service, contrôles d'accès, collecte de six mois
acceptés via orchard, appel FastAPI et stockage versionné de la prévision.
Ensuite seulement : routes gateway et affichage de la prévision côté frontend.
Les listes historiques ci-dessus ne constituent pas un état actualisé de toutes
les livraisons ; l'audit de provenance LF/CRLF des parcelles reste à traiter.

## Après livraison d’analysis-service

Le calcul Java, l'appel FastAPI et la persistance versionnée sont implémentés.
L'accès aux parcelles est recontrôlé via Orchard et les tests incluent une recette
réelle avec concurrence et persistance. Voir backend/analysis-service/VALIDATION.md.
Prochaine étape : ajouter les routes forecasts à la gateway puis le calcul et
la consultation dans Next.js ; réaliser ensuite la recette depuis le navigateur.
Les paragraphes précédents décrivent l'historique des priorités.


## Après intégration des prévisions dans Next.js

Les routes forecasts précèdent désormais les routes Orchard dans la gateway.
L'interface propose calcul, reprise idempotente, détail et historique paginé,
avec session HttpOnly et renouvellement des jetons côté serveur.
Le profil `full` et son fichier complémentaire connectent les sept services.
Voir VALIDATION_PREVISIONS.md pour les vérifications et leurs limites.

Travaux suivants : préparer une PR de l'ensemble des changements locaux et faire
la revue d'équipe ; vérifier le démarrage sur un clone neuf et le partage des
artefacts ; résoudre l'audit de provenance LF/CRLF ; compléter l'observabilité et
le déploiement (HTTPS, secrets, sauvegardes, sessions partagées si plusieurs
instances Next.js). La validation agronomique terrain reste nécessaire avant
d'interpréter une prévision comme une alerte de santé des oliviers.
