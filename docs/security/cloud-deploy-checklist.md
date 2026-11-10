# Cloud deploy checklist (follow-up R-9)

Settings that live in the Supabase, Render, Vercel and provider dashboards cannot be committed.
Work through this list for every new environment, then run the two automated checks at the end.

## Supabase project

- [ ] Region: Mumbai (`ap-south-1`) if available (docs/08 §8).
- [ ] `supabase link --project-ref <ref>` then `supabase db push`. Four migrations must apply, including
      `20261110000002_api_role_no_direct_access.sql`. If it fails on `grant authenticated to meetwise_api`,
      run that migration in the SQL editor as the `postgres` role.
- [ ] Auth → Providers → Email: minimum password length **10** (FSD S-01).
- [ ] Auth → "Confirm email": **off for the demo** (DD-06), **on before any external user**, with SMTP configured.
- [ ] Auth → anonymous sign-ins: **off**.
- [ ] Auth → URL configuration: Site URL = the Vercel URL; redirect allow list = the Vercel URL.
- [ ] Auth → rate limits left at defaults or stricter.
- [ ] Storage: bucket `meeting-audio` exists and is **private**.
- [ ] Database → backups: daily backups on (Pro plan for the pilot; point-in-time recovery if available).
- [ ] Use the **pooled** connection string (port 6543) as `DATABASE_URL`; never expose it to the frontend.

## Render (API)

- [ ] Deployed from `render.yaml`; `APP_ENV=production` (refuses fake providers, free Gemini tier, http origins).
- [ ] Secrets set in the dashboard only: Supabase URL / anon / service-role / JWT secret (or empty for JWKS),
      `DATABASE_URL`, `ASSEMBLYAI_API_KEY`, `GEMINI_API_KEY` (paid tier), optional `SENTRY_DSN`.
- [ ] `FRONTEND_ORIGIN` = the exact Vercel URL (https, no trailing slash).
- [ ] One instance (in-process background processing, DD-01). Rate limits are already shared via Postgres (R-1).

## Vercel (frontend)

- [ ] Root directory `frontend/`; env: `VITE_API_BASE_URL`, `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`,
      optional `VITE_SENTRY_DSN`. Never put the service-role key here.
- [ ] If the API is not on `*.onrender.com`, add its host to `connect-src` in `frontend/vercel.json`.

## Providers and monitoring

- [ ] AssemblyAI and Gemini: paid plans, spend limits / budget alerts set; record data handling in
      `docs/security/provider-readiness.md`.
- [ ] Sentry (optional): project created, DSNs set; check one test event shows no request body or message text.

## Automated checks (run after every deploy)

1. **Database**: paste `supabase/checks/deploy_checks.sql` into the SQL editor. An empty result means pass.
2. **HTTP**:
   ```bash
   python3 scripts/check_deploy.py --api https://<api>.onrender.com --web https://<app>.vercel.app
   ```
   All checks must pass (health, DB, headers, 401s, CORS, CSP with Trusted Types, HSTS, docs disabled).
3. **Two-user check** (demo DoD): user B sees an empty dashboard and "We couldn't find that." for user A's meeting URL.
