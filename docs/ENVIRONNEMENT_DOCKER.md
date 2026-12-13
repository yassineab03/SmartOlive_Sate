# Environnement Docker de développement

## Ce qui démarre

Un conteneur PostgreSQL 16 / PostGIS 3.5, trois bases indépendantes et un volume
nommé `olivesmart_postgres_data`. Le partage d'un serveur est un choix local
pour limiter les ressources : chaque service reste propriétaire de sa base.
Les comptes applicatifs ne sont pas superutilisateurs et ne peuvent ni créer
d'autres bases ou rôles, ni se connecter aux bases des autres services.
PostGIS est activé dans la base orchard. Aucune donnée IA n'est importée ici.

Le lancement par défaut démarre seulement la base. Le profil `auth` ajoute
auth-service, implémenté avec Spring Security :

```powershell
.\scripts\setup-auth.ps1
docker compose --profile auth up -d --build --wait
```

Il expose l'API sur `127.0.0.1:8081` et conserve sa clé RSA dans le volume
`olivesmart_auth_keys`. [Guide auth-service](../backend/auth-service/README.md).
Les autres applications ne sont pas encore démarrées par Compose.

Le profil `orchard` inclut aussi orchard-service sur `127.0.0.1:8082` et active
l'authentification dont il dépend :

```powershell
docker compose --profile orchard up -d --build --wait
```

Le chargement de l'historique reste une action explicite depuis les fichiers
locaux. Voir `backend/orchard-service/README.md` pour importer et affecter les accès.

## Premier démarrage sur Windows

Installer Git et Docker Desktop, avec son moteur Linux opérationnel. Utiliser
Docker Compose v2 ou ultérieur. Depuis une branche contenant l'infrastructure,
dans PowerShell à la racine du dépôt :

```powershell
.\scripts\setup-env.ps1
docker compose config --quiet
docker compose up -d --wait
docker compose ps
docker compose exec -T postgres bash /opt/olivesmart/check-access.sh
```

Le script génère cinq mots de passe aléatoires dans `.env`, sans les afficher
(quatre pour les comptes de bases et un pour l'administrateur applicatif local).
Il refuse d'écraser un `.env` existant. Si la politique PowerShell bloque le
script local, on peut le lancer pour cette invocation avec :

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup-env.ps1
```

Alternative manuelle : copier `.env.example` vers `.env`, puis remplacer les
cinq mots de passe avant le premier lancement. Sur Linux/macOS, utiliser
`cp .env.example .env` et modifier ces valeurs. Ne pas committer ni partager `.env`.
Le contrôle `config --quiet` valide le fichier sans afficher les mots de passe.

## Connexions

Valeurs par défaut ; lire les mots de passe dans son propre `.env` :

| Service propriétaire | Base | Compte | JDBC depuis le PC |
|---|---|---|---|
| auth-service | auth | auth_app | jdbc:postgresql://localhost:5432/auth |
| orchard-service | orchard | orchard_app | jdbc:postgresql://localhost:5432/orchard |
| analysis-service | analysis | analysis_app | jdbc:postgresql://localhost:5432/analysis |

Depuis de futurs conteneurs du même projet Compose, remplacer `localhost` par
`postgres` et utiliser le port interne `5432`. Les comptes et mots de passe seront
injectés dans chaque application ; aucune n'utilise le compte administrateur.
Le compte `POSTGRES_USER` sert seulement à l'administration locale.

Le port hôte est limité à `127.0.0.1`. Si 5432 est occupé, modifier
`POSTGRES_PORT=5433` dans `.env`, relancer Compose et adapter le port de connexion
depuis le PC. Le port interne reste 5432. Les noms de bases et de rôles doivent
être distincts, en minuscules, et rester différents des noms système.

## Utilisation quotidienne

```powershell
docker compose up -d --wait
docker compose ps
docker compose logs --tail 60 postgres
docker compose stop
```

`stop` arrête le conteneur. `docker compose down` retire conteneur et réseau en
conservant le volume. Le prochain `up` retrouve les données.
Ne pas utiliser `down -v` pour un arrêt courant : cette option supprime le volume.

## Validation

Le healthcheck vérifie les connexions TCP avec les vrais comptes applicatifs
et l'extension PostGIS. Le conteneur devient sain une fois l'initialisation finie.

```powershell
docker compose exec -T postgres bash /opt/olivesmart/check-access.sh
python scripts/check_database_persistence.py
```

Le premier contrôle vérifie lecture/écriture, refus des accès croisés, absence
de privilèges élevés, rejet d'un mauvais mot de passe et une géométrie PostGIS.
Ses écritures sont annulées. Le second crée une petite table temporaire de contrôle,
recrée le conteneur sans supprimer le volume, vérifie sa conservation et retire la
table. Il peut aussi être lancé avec `.\.venv\Scripts\python.exe`.
Ces contrôles sont exécutés dans le job GitHub Actions `database-checks`.

## Changer des paramètres après initialisation

Les scripts d'initialisation ne s'exécutent que sur un volume vide. Modifier les
noms ou mots de passe dans `.env` ne modifie pas automatiquement les comptes
déjà stockés. Conserver `.env` d'une session à l'autre. Pour faire évoluer une
base existante, appliquer une migration ou une rotation explicite avec les
identifiants administrateur, puis synchroniser la configuration des services.
Ne pas supprimer le volume pour corriger une simple erreur de connexion.

Les futures tables métier seront créées par les migrations de chaque service.
Les images et scripts de ce dépôt sont destinés au développement ; les réglages
de déploiement seront définis séparément.

Références : [image PostGIS](https://hub.docker.com/r/postgis/postgis),
[initialisation de l'image PostgreSQL](https://hub.docker.com/_/postgres).
