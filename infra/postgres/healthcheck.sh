#!/usr/bin/env bash
set -euo pipefail

# TCP checks require the final server and validate each application's real password.
for prefix in AUTH ORCHARD ANALYSIS; do
  db_key="${prefix}_DB"; user_key="${prefix}_DB_USER"; password_key="${prefix}_DB_PASSWORD"
  PGPASSWORD="${!password_key}" psql -X -h 127.0.0.1 -U "${!user_key}" -d "${!db_key}" \
    -v ON_ERROR_STOP=1 -qAt -c 'SELECT 1' >/dev/null
done
PGPASSWORD="$ORCHARD_DB_PASSWORD" psql -X -h 127.0.0.1 -U "$ORCHARD_DB_USER" \
  -d "$ORCHARD_DB" -v ON_ERROR_STOP=1 -qAt -c 'SELECT PostGIS_Version()' >/dev/null
