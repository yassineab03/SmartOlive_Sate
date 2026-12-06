#!/usr/bin/env bash
# Integration test: actual password authentication, writes, spatial SQL and isolation.
set -euo pipefail
query() {
  PGPASSWORD="$3" psql -X -h 127.0.0.1 -U "$2" -d "$1" -v ON_ERROR_STOP=1 -qAt -c "$4"
}

for prefix in AUTH ORCHARD ANALYSIS; do
  db_key="${prefix}_DB"; user_key="${prefix}_DB_USER"; password_key="${prefix}_DB_PASSWORD"
  db="${!db_key}"; role="${!user_key}"; password="${!password_key}"
  flags=$(query "$db" "$role" "$password" 'SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication FROM pg_roles WHERE rolname = current_user')
  [[ "$flags" == f ]] || { echo "Elevated service role: $prefix" >&2; exit 1; }
  result=$(query "$db" "$role" "$password" 'BEGIN; CREATE TABLE public.olivesmart_access_probe (value integer); INSERT INTO public.olivesmart_access_probe VALUES (42); SELECT value FROM public.olivesmart_access_probe; ROLLBACK;')
  [[ "$result" == 42 ]] || { echo "Write/read failed: $prefix" >&2; exit 1; }
  for target in "$AUTH_DB" "$ORCHARD_DB" "$ANALYSIS_DB" postgres; do
    if [[ "$target" != "$db" ]] && query "$target" "$role" "$password" 'SELECT 1' >/dev/null 2>&1; then
      echo "Unexpected cross-database access: $prefix -> $target" >&2; exit 1
    fi
  done
  if query "$db" "$role" 'intentionally-invalid-password' 'SELECT 1' >/dev/null 2>&1; then
    echo "Password authentication not enforced: $prefix" >&2; exit 1
  fi
  echo "OK: $prefix owns its data, has no elevated privileges, and cannot access other databases."
done
geometry=$(query "$ORCHARD_DB" "$ORCHARD_DB_USER" "$ORCHARD_DB_PASSWORD" \
  "SELECT ST_SRID(ST_GeomFromText('POINT(-5 34)', 4326))")
[[ "$geometry" == 4326 ]] || { echo 'PostGIS geometry check failed' >&2; exit 1; }
echo 'OK: PostGIS geometry query; all temporary writes rolled back.'
