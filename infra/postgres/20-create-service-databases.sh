#!/usr/bin/env bash
# Executed by the official image on a new volume, after its PostGIS setup.
set -euo pipefail

# Restrict names to portable identifiers and reject overlapping identities.
declare -A db_names=() role_names=()
for prefix in AUTH ORCHARD ANALYSIS; do
  db_key="${prefix}_DB"; user_key="${prefix}_DB_USER"; password_key="${prefix}_DB_PASSWORD"
  db="${!db_key}"; role="${!user_key}"
  [[ "$db" =~ ^[a-z][a-z0-9_]{0,62}$ && "$role" =~ ^[a-z][a-z0-9_]{0,62}$ ]] || {
    echo 'Database and service role names must be lowercase SQL identifiers.' >&2; exit 1;
  }
  [[ -n "${!password_key}" && "$role" != "$POSTGRES_USER" && "$role" != pg_* ]] || {
    echo 'Each service requires a password and a distinct non-admin role.' >&2; exit 1;
  }
  [[ "$db" != postgres && "$db" != template* && -z "${db_names[$db]:-}" && -z "${role_names[$role]:-}" ]] || {
    echo 'Each service requires a distinct, non-system database and role.' >&2; exit 1;
  }
  db_names[$db]=1; role_names[$role]=1
done

for prefix in AUTH ORCHARD ANALYSIS; do
  db_key="${prefix}_DB"; user_key="${prefix}_DB_USER"; password_key="${prefix}_DB_PASSWORD"
  psql -X --username "$POSTGRES_USER" --dbname postgres --set ON_ERROR_STOP=1 \
    --set db="${!db_key}" --set role="${!user_key}" --set password="${!password_key}" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L', :'role', :'password') \gexec
SELECT format('CREATE DATABASE %I OWNER %I TEMPLATE template0', :'db', :'role') \gexec
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', :'db') \gexec
SQL
  psql -X --username "$POSTGRES_USER" --dbname "${!db_key}" --set ON_ERROR_STOP=1 \
    --set role="${!user_key}" <<'SQL'
REVOKE ALL ON SCHEMA public FROM PUBLIC;
SELECT format('GRANT USAGE, CREATE ON SCHEMA public TO %I', :'role') \gexec
SQL
done

psql -X --username "$POSTGRES_USER" --dbname "$ORCHARD_DB" --set ON_ERROR_STOP=1 <<'SQL'
CREATE EXTENSION IF NOT EXISTS postgis;
SQL

# No implicit service access to the admin or image template databases.
psql -X --username "$POSTGRES_USER" --dbname postgres --set ON_ERROR_STOP=1 <<'SQL'
SELECT format('REVOKE CONNECT ON DATABASE %I FROM PUBLIC', datname)
FROM pg_database WHERE datname IN ('postgres', 'template1', 'template_postgis') \gexec
SQL
echo 'Initialized three isolated service databases; PostGIS enabled for orchard.'
