#!/bin/sh
# Applies supabase/migrations/*.sql in order, once each (tracked in local_meta.applied_migrations).
# Runs inside the `migrate` container after Auth and Storage have created their schemas.
set -eu
export PGPASSWORD="$POSTGRES_PASSWORD"
PSQL="psql -v ON_ERROR_STOP=1 -h db -U postgres -d postgres -q"
$PSQL -c "create schema if not exists local_meta; create table if not exists local_meta.applied_migrations (name text primary key, applied_at timestamptz not null default now());"
# Local shim: Supabase cloud grants the API roles access to storage tables; RLS policies then apply.
$PSQL -c "grant all on all tables in schema storage to anon, authenticated, service_role; alter default privileges for role supabase_storage_admin in schema storage grant all on tables to anon, authenticated, service_role;"
for f in $(ls /migrations/*.sql | sort); do
  name=$(basename "$f")
  done_already=$($PSQL -tAc "select 1 from local_meta.applied_migrations where name = '$name'")
  if [ "$done_already" = "1" ]; then
    echo "skip  $name"
  else
    echo "apply $name"
    $PSQL --single-transaction -f "$f"
    $PSQL -c "insert into local_meta.applied_migrations (name) values ('$name')"
  fi
done
# Least-privilege login for the API (migration 20261110000005); password from docker/.env.
if [ -n "${APP_DB_PASSWORD:-}" ]; then
  $PSQL -v pw="$APP_DB_PASSWORD" <<'SQL'
alter role meetwise_app with login password :'pw';
SQL
fi
echo "migrations done"
