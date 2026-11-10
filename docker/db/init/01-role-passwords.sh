#!/bin/sh
# Give the service roles the same password as POSTGRES_PASSWORD (local only).
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<SQL
alter role authenticator with password '${POSTGRES_PASSWORD}';
alter role supabase_auth_admin with password '${POSTGRES_PASSWORD}';
alter role supabase_storage_admin with password '${POSTGRES_PASSWORD}';
SQL
