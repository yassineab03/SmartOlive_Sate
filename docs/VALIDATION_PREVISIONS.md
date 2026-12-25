# Validation de l'intégration des prévisions

La version locale relie Next.js/BFF, API Gateway, Analysis, Orchard et FastAPI.
PostgreSQL conserve les prévisions versionnées. Le mode démonstration reste
distinct et produit uniquement des valeurs fictives.

## Vérifications exécutées

| Vérification | Résultat |
| --- | --- |
| Gateway : compilation, sécurité et routage HTTP | 91 tests réussis, aucun échec |
| Frontend : TypeScript, ESLint et compilation de production | Réussis |
| Playwright : démo bureau/mobile et BFF avec serveur HTTP simulé | 16 tests réussis |
| Parcours navigateur avec les sept vrais conteneurs | Réussi en 1440 × 1000 et 390 × 844 |
| Configuration Compose complète | Valide ; sept services healthy |
| Contrôle des modifications Git | `git diff --check` sans erreur |

La suite Gateway vérifie notamment la priorité de routage vers Analysis, les
trois rôles autorisés, le Bearer original, le corps POST et les refus anonymes.
La suite frontend vérifie également la reprise d'une demande après réponse
perdue et rechargement de l'onglet, avec un mois cible différent du mois par défaut.
Le même UUID est conservé ; préparer explicitement un nouveau calcul le remplace.

## Recette réelle

Un compte FARMER temporaire reçoit une affectation à une parcelle réellement
importée : `Doukkala_Trees_20240422_001`. La fenêtre couvre août 2024 à janvier
2025 et le mois cible est février 2025. Sur ordinateur comme sur mobile :

- Calcul via l'interface : NDVI `0.40607190132141113`, affiché **0,4061**.
- Version : `sentinel_enriched_active_20261205-GRU_50-023da3b13129`.
- La réponse est exactement égale à celle de FastAPI avec les six mêmes entrées.
- Détail, historique et rechargement du résultat enregistré : réussis.
- Répéter le même requestId retourne le même identifiant de prévision.
- Réutiliser ce requestId pour un autre mois retourne 409.
- Une fenêtre sans données retourne 422 ; une origine étrangère retourne 403.
- Révoquer l'affectation retourne 404 ; l'interface affiche le refus et retire le résultat courant.
- Supprimer le cookie provoque le retour à la connexion avec le message de session expirée.
- Aucun débordement horizontal de la page ; le tableau des entrées défile dans son cadre.

Les prévisions, comptes, sessions en base et affectations temporaires sont
nettoyés par la recette. Les données scientifiques importées restent présentes.
Les captures conservent un résultat de test qui a ensuite été supprimé :
[ordinateur](screenshots/forecast-real-bureau.png) et
[mobile](screenshots/forecast-real-mobile.png).

Les preuves détaillées de cette exécution restent localement dans `.runtime/` :
`forecast-stack.log`, `forecast-check-final.log`, `forecast-real-recipe.json` et
`forecast-real-success.log`. Ces fichiers ne contiennent pas de jetons ni de mots
de passe. Ils ne sont pas destinés à être versionnés.

## Reproduire

Après préparation de `.env`, des données Orchard et du modèle selon leurs guides,
depuis la racine, avec Docker Desktop en mode Linux :

```powershell
docker compose -f compose.yaml -f compose.full.yaml --profile full up -d --build --wait
docker build --target browser-tests -t olivesmart-forecast-browser ./frontend
docker run --rm olivesmart-forecast-browser
.\.venv\Scripts\python.exe frontend/tools/check_real_forecasts.py
```

La dernière commande utilise l'administrateur local configuré dans `.env` pour
créer puis supprimer un compte de recette. Elle exige une parcelle parmi les
20 premières avec six observations acceptées d'août 2024 à janvier 2025 et le
frontend sur le port 3000. Elle ne charge aucun nouveau jeu scientifique.
L'image de test partage l'espace réseau de `olivesmart-frontend-1`, puis appelle
l'interface à son origine autorisée. Les identifiants temporaires transitent par
stdin ; les secrets ne figurent pas dans les arguments Docker ni dans le rapport.
Les conteneurs de recette sont conservés pour récupérer les captures ; leur nom
figure dans le rapport JSON local. La cible Docker de production reste `runtime`.

Pour les tests hors Docker : suivre les commandes du guide frontend et exécuter
`mvn verify` dans le module Gateway. Les workflows existants lancent ces suites
sur les PR concernées ; aucune exécution distante n'a été déclenchée ici.

## Portée et suite

Cette recette vérifie le bon fonctionnement de l'intégration et la concordance
numérique avec le modèle. Elle ne mesure pas sa précision scientifique sur un
nouveau jeu de test ni sa fiabilité agronomique terrain. La prévision porte sur
un mois et ne constitue pas un diagnostic de maladie ou de stress hydrique.

Les modifications restent locales, sans commit ni push. La suite est la revue
d'équipe et la PR, un essai sur un clone neuf avec les artefacts partagés,
l'audit de provenance LF/CRLF déjà signalé et la préparation du déploiement.
Pour plusieurs instances Next.js, remplacer les sessions en mémoire par un
stockage partagé avec renouvellement sérialisé. Prévoir HTTPS, gestion des
secrets, sauvegardes et observabilité avant la mise en production.
