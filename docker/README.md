# Local Supabase-compatible stack (Docker)

For development and tests we run our own small Supabase-shaped stack instead of `supabase start`.
Production and pre-production testing use a real Supabase project: only the `.env` values change.

| Service | Image | Purpose | Host port |
| --- | --- | --- | --- |
| `db` | `postgres:16-alpine` | Postgres with Supabase roles (`anon`, `authenticated`, `service_role`, …) | `127.0.0.1:54322` |
| `auth` | `supabase/gotrue` | Supabase Auth (email/password; email confirmation **off**, DD-06) | via gateway |
| `storage` | `supabase/storage-api` | Supabase Storage (file backend in a Docker volume) | via gateway |
| `gateway` | `kong:2.8.1` | Same URL shape as Supabase: `/auth/v1`, `/storage/v1` | `127.0.0.1:54321` |
| `migrate` | `postgres:16-alpine` | Applies `supabase/migrations/*.sql` once each, then exits | — |
| `mailpit` (profile `email`) | `axllent/mailpit` (MIT) | Catches confirmation emails | `127.0.0.1:54324` |

## First run

```bash
python3 docker/gen_env.py                       # creates docker/.env, backend/.env, frontend/.env (never overwrites)
docker compose -f docker/docker-compose.yml up -d
docker/scripts/verify.sh                         # RLS + signup checks
```

`gen_env.py` generates a random JWT secret, the anon/service-role keys signed with it and a
Postgres password. It never prints them. The `.env` files are git-ignored.

## Everyday commands

```bash
docker compose -f docker/docker-compose.yml up -d          # start
docker compose -f docker/docker-compose.yml up migrate     # apply new migrations
docker compose -f docker/docker-compose.yml down           # stop (keeps data)
docker compose -f docker/docker-compose.yml down -v        # reset: wipes DB and storage volumes
```

## Testing email confirmation (follow-up R-4)

Confirmation is **off** for the demo (DD-06). To test the real flow locally:

```bash
echo "MAILER_AUTOCONFIRM=false" >> docker/.env
docker compose -f docker/docker-compose.yml --profile email up -d --force-recreate auth mailpit
```

Sign up in the app, open http://127.0.0.1:54324 (Mailpit) and click the link; it signs you in.
Signing in before confirming shows E-AUTH-02 with **Resend link**. Remove the line from
`docker/.env` and recreate `auth` to switch back.

## Moving to a real Supabase project

1. Apply the migrations: `supabase link --project-ref <ref>` then `supabase db push`, or paste them in the SQL editor.
2. In the dashboard: Auth → turn off "Confirm email" for the demo; check the `meeting-audio` bucket is private.
3. Put the project URL, anon key, service-role key, JWT secret and pooled `DATABASE_URL` in `backend/.env`
   and the URL + anon key in `frontend/.env`.

## Differences from Supabase cloud (local only)

- `docker/db/init/00-supabase-roles.sql` recreates the roles, schemas and default grants a Supabase project has.
- `scripts/migrate.sh` grants the API roles access to `storage` tables, as Supabase cloud does (RLS still applies).
- No PostgREST, Realtime or Studio: the app only uses Auth and Storage from Supabase (CLAUDE.md "Stack").
