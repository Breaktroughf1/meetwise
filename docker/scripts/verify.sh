#!/bin/sh
# Verifies the local stack: RLS (SQL) + auth signup rules and gateway routing (HTTP).
set -eu
cd "$(dirname "$0")/.."
COMPOSE="docker compose -f docker-compose.yml"
$COMPOSE exec -T db psql -q -U postgres -d postgres < tests/rls_check.sql
ANON_KEY=$(grep '^ANON_KEY=' .env | cut -d= -f2-)
URL=http://127.0.0.1:54321
EMAIL="verify-$(date +%s)@example.test"
# TC-01 (HTTP side): signup without 18+ metadata must fail.
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$URL/auth/v1/signup" -H "apikey: $ANON_KEY" \
  -H 'Content-Type: application/json' -d "{\"email\":\"x-$EMAIL\",\"password\":\"long-enough-pass\"}")
[ "$code" -ge 400 ] || { echo "FAIL: signup without 18+ returned $code"; exit 1; }
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$URL/auth/v1/signup" -H "apikey: $ANON_KEY" \
  -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"long-enough-pass\",\"data\":{\"adult_confirmed\":true,\"privacy_notice_version\":\"v0.1\"}}")
[ "$code" = "200" ] || { echo "FAIL: valid signup returned $code"; exit 1; }
$COMPOSE exec -T db psql -q -U postgres -d postgres -c "delete from auth.users where email = '$EMAIL'" >/dev/null
echo "Auth checks passed"
