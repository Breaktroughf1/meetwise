# Cloud deploy checklist (M1 #24, decision PLAN-01)

Hosted stack: **Supabase cloud** (database, auth, storage) · **Render** (API, from `render.yaml`) ·
**Vercel** (web app, from `frontend/vercel.json`) · **Resend** (auth emails). Settings that live in
dashboards cannot be committed: work through this list for every new environment, then run the
automated checks at the end. Never paste secrets into the repository, issues or chat.

Until the pilot (M7) the hosted beta runs as `APP_ENV=staging` with the Gemini **free** tier
(AI-03): the web app then tells users that Google may use the content. At M7 switch to
`APP_ENV=production` and `GEMINI_TIER=paid` (PLAN-01 Q2); production refuses the free tier.

## 1. Supabase project

- [ ] Region: Mumbai (`ap-south-1`) if available (docs/08 §8).
- [ ] Apply the migrations: `supabase link --project-ref <ref>` then `supabase db push` (all files in
      `supabase/migrations/`, currently up to `…0009_meeting_vocabulary.sql`). If
      `20261110000002_api_role_no_direct_access.sql` fails on `grant authenticated to meetwise_api`,
      run that file in the SQL editor as `postgres` and push again.
- [ ] API login role (migration `…0005` creates it without login). In the SQL editor, with a long
      random password from a password manager:
      `alter role meetwise_app with login password '<password>';`
- [ ] `DATABASE_URL` for Render: the **transaction pooler** (port 6543) with the pooler user format
      `meetwise_app.<ref>`:
      `postgresql://meetwise_app.<ref>:<password>@<pooler-host>:6543/postgres`
      (the API already disables prepared statements for the pooler). Never use the `postgres` user.
- [ ] Storage: bucket `meeting-audio` exists and is **private**; no public or anon policies.
- [ ] Auth → URL configuration: Site URL = the Vercel URL; redirect allow list = the Vercel URL.
- [ ] Auth → Email: minimum password length **10** (FSD S-01); "Confirm email" **on**, with Resend
      SMTP (section 4, issue #27).
- [ ] Auth → anonymous sign-ins **off**; MFA: TOTP **enabled** (RR-5; the API enforces aal2).
- [ ] Optional, AUTH-06: Auth → Providers → Google **on** with a Google Cloud OAuth client (web
      application; authorised redirect URI `https://<ref>.supabase.co/auth/v1/callback`); then set
      `VITE_GOOGLE_AUTH=true` on Vercel. First Google sign-ins go through the Welcome step (18+ and
      privacy notice) before a profile exists.
- [ ] Auth → leaked-password protection (HIBP) on, where the plan offers it (RR-5).
- [ ] Auth → sessions: access token expiry **900 s**; refresh-token rotation on, reuse interval
      **10 s**; inactivity timeout 7 days and time-box 30 days where the plan offers it (RR-7).
- [ ] JWT: projects using signing keys (JWKS) need no JWT secret on Render; note the issuer
      `https://<ref>.supabase.co/auth/v1` for `SUPABASE_JWT_ISSUER`.
- [ ] Database → backups: daily backups on (Pro plan for the pilot; point-in-time recovery if available).

## 2. Render (API)

- [ ] New Blueprint from this repository (`render.yaml`): one web service `meetwise-api`, built from
      `backend/Dockerfile`; `autoDeploy` is off, so deploy deliberately from `main`.
- [ ] Secrets (`sync: false`) entered in the dashboard: `FRONTEND_ORIGIN` (exact Vercel URL, https,
      no trailing slash), `SUPABASE_URL`, `SUPABASE_JWT_ISSUER`, `SUPABASE_ANON_KEY`,
      `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET` (empty with JWKS), `DATABASE_URL`,
      `ASSEMBLYAI_API_KEY`, `GEMINI_API_KEY`, optional `SENTRY_DSN`.
- [ ] Free plan: the service sleeps after ~15 minutes idle and the first request takes about a minute.
      Open the app a minute before a demo. Jobs are durable, so nothing is lost while it sleeps.
- [ ] Pilot (M7): plan `starter`, uncomment the `meetwise-worker` service in `render.yaml`, set
      `WORKER_ENABLED=false` on the API, `APP_ENV=production`, `GEMINI_TIER=paid`.

## 3. Vercel (web app)

- [ ] Project root `frontend/` (framework Vite, settings from `frontend/vercel.json`).
- [ ] Environment (public values only): `VITE_API_BASE_URL` = the Render URL,
      `VITE_SUPABASE_URL` = `https://<ref>.supabase.co`, `VITE_SUPABASE_ANON_KEY` = the anon /
      publishable key, optional `VITE_SENTRY_DSN`. Never put the service-role key here.
- [ ] Set the exact hosts in the CSP, then commit the change (the committed `.invalid` placeholders
      block all API calls until this is done; wildcards are refused):
      ```bash
      python3 scripts/set_web_hosts.py --api https://<api>.onrender.com --supabase https://<ref>.supabase.co
      ```
      Add `--sentry https://<org>.ingest.<region>.sentry.io` if Sentry is used.

## 4. Resend (auth emails, DD-06)

- [ ] Verify the sending domain (SPF, DKIM) in Resend; create an API key restricted to sending.
- [ ] Supabase → Auth → SMTP: host `smtp.resend.com`, port `465`, user `resend`, password = the
      Resend API key, sender e.g. `MeetWise <no-reply@your-domain>`.
- [ ] Supabase → Auth → Email Templates: paste `supabase/templates/confirmation.html` into **Confirm
      signup** and `supabase/templates/recovery.html` into **Reset password**; subjects
      "Confirm your MeetWise account" and "Reset your MeetWise password" (FSD "Auth emails").
- [ ] Send a test confirmation and password reset to a real inbox (issue #27).
- [ ] Render: `EMAIL_PROVIDER=resend`, `EMAIL_FROM` (the verified sender), `RESEND_API_KEY` (sending
      access only) and a long random `LINK_SECRET`; check that a reminder digest and a workspace
      invitation arrive (ENG-01).

## 5. Providers and monitoring

- [ ] AssemblyAI and Gemini keys set on Render only. Until M7 the Gemini key may be on the free tier
      (`GEMINI_TIER=free`, honest notice shown); from M7 paid plans with spend limits and budget
      alerts. Record data handling in `docs/security/provider-readiness.md`.
- [ ] Sentry (optional): project created, DSNs set; check one test event shows no request body or
      message text.

## 5b. Pilot readiness (M7)

- [ ] Paid AI tiers for the pilot (PRV-05, PLAN-01 Q2): Render `APP_ENV=production`,
      `GEMINI_TIER=paid`, AssemblyAI and Gemini on paid plans with spend limits and budget alerts
      (production refuses the free tier at start-up).
- [ ] Availability monitoring: set the repository variable `HEALTH_URL` (Settings → Secrets and
      variables → Actions → Variables) to the Render URL; the `Uptime` workflow then checks
      `/api/health` every 15 minutes and a failed run alerts by email. Render's own health check
      uses the same path.
- [ ] Analytics dashboard (M8): set `ADMIN_USER_IDS` on the API to the owner's Supabase user id
      (Authentication → Users); `/admin/metrics` then works for that account only (404 for others).
- [ ] Load test (NFR-02) on the hosted stack before inviting pilot users: 20 concurrent jobs; locally
      `LOAD_TEST=1 uv run pytest -q -s tests/integration/test_load.py` (fake providers).

## 6. Automated checks (after every deploy)

1. **Database**: paste `supabase/checks/deploy_checks.sql` into the SQL editor. An empty result means pass.
2. **HTTP** (hosted mode, no `--dev`):
   ```bash
   python3 scripts/check_deploy.py --api https://<api>.onrender.com --web https://<app>.vercel.app
   ```
   All checks must pass: health, database, headers, 401s, CORS, CSP with Trusted Types and exact
   hosts (no wildcards or placeholders), HSTS on both, API docs disabled.
3. **AI providers**: on Render's shell, `python -m scripts.check_ai` and (with a short recording)
   `python -m scripts.check_stt < recording.m4a`.
4. **Two-user check**: user B sees an empty dashboard and "We couldn't find that." for user A's
   meeting URL.
