# MeetWise: how to demonstrate the MVP

Step-by-step guide for presenting MeetWise from a laptop, with everything running locally in
Docker. It covers one-time setup, a preflight checklist, a timed demo script (core product, then
trust and security), a backup plan and troubleshooting.

Branch: `develop` · Demo date: **Sat 14 Nov 2026** · Plan: `docs/demo/00-mvp-demo-plan.md`

---

## 1. What you need

| Item | Notes |
| --- | --- |
| Laptop with **Docker Desktop** (or Docker Engine + Compose v2) | 8 GB RAM free for the stack; **+1.5 GB** if you show malware scanning |
| `git`, `python3` | `./meetwise` uses them to generate local secrets |
| A browser (Chrome/Edge/Firefox) | Use a **separate browser profile** for the second user in the isolation demo |
| A phone with an **authenticator app** | Google Authenticator, Microsoft Authenticator, 1Password, … (for the MFA demo) |
| Demo recording (optional) | `fixtures/audio/demo-sprint-planning.m4a`: 3 people reading `fixtures/transcripts/demo-sprint-planning.txt` (4–6 min). Git-ignored, never committed |
| Real AI keys (optional) | AssemblyAI + Gemini **paid tier**. Without them the app runs in clearly labelled **demo mode** with simulated results |
| Internet | Only for real AI providers and the breached-password check. Everything else works offline |

---

## 2. One-time setup (the day before)

```bash
git clone https://github.com/Breaktroughf1/meetwise.git
cd meetwise
git checkout develop
./meetwise up        # first run: generates secrets, builds images, starts everything (5–10 min)
./meetwise verify    # must end with "16/16 checks passed" twice
```

Open **http://localhost:5173**. That is the only address the browser needs: the web server also
forwards `/api` (the API) and `/auth/v1` (sign-in) on the same origin.

### Optional: real transcription and notes

Edit `backend/.env` (never commit it):

```
STT_PROVIDER=assemblyai
LLM_PROVIDER=gemini
ASSEMBLYAI_API_KEY=...
GEMINI_API_KEY=...        # paid tier only (free tier may use content for training)
```

Then run `./meetwise up` again. The demo-mode banner disappears. Check the keys once with:

```bash
cd spike && uv run smoke.py ../fixtures/transcripts/demo-sprint-planning.txt
```

### Optional: HTTPS

```bash
./meetwise up --https    # also serves https://localhost:5443 (remembered for later runs)
```

Install [mkcert](https://github.com/FiloSottile/mkcert) and run `mkcert -install` once first if you
want a certificate the browser trusts. Without it, the browser shows a warning once.

### Optional: malware scanning

```bash
./meetwise up --scan     # adds ClamAV (first start downloads signatures; wait until healthy)
```

### Rehearse

Run the whole script in section 4 **twice**, end to end, without touching the terminal.

---

## 3. Preflight checklist (T-60 minutes)

- [ ] Docker Desktop running; laptop on mains power; notifications off (Focus mode).
- [ ] `./meetwise up` → all services healthy; `./meetwise verify` → `16/16 checks passed` (both runs).
- [ ] AI providers answer: `./meetwise check-ai` (PASS; header shows the model and tier) and `./meetwise check-stt fixtures/audio/demo-sprint-planning.m4a` (PASS with 3 speakers). If either fails, use the seeded backup meeting.
- [ ] Open http://localhost:5173 and the mail catcher at http://127.0.0.1:54324 in two tabs.
- [ ] **Presenter account:** register `presenter@example.test` (any password of 10+ characters that is not a common one), then open Mailpit at http://127.0.0.1:54324 and click **Confirm my email** (email confirmation is on, DD-06).
      On the sign-in page tick **Keep me signed in on this device**, so opening extra tabs doesn't ask you to sign in again (see section 6).
- [ ] **Backup meeting** (already processed, used if anything fails live):
      ```bash
      ./meetwise seed presenter@example.test 2026-11-14
      ```
- [ ] **Second user** for the isolation demo, in another browser profile: register `guest@example.test`.
- [ ] Files ready on the desktop: the demo recording (or `fixtures/transcripts/demo-sprint-planning.txt`).
      If you show malware scanning, prepare `eicar.txt` (section 4, step C5). Your own antivirus may quarantine it, which is fine and makes a good talking point.
- [ ] Browser zoom 110–125 %; close unrelated tabs; DevTools closed (open it only for step C1).
- [ ] Backup video of the full flow recorded (3 minutes).

---

## 4. Demo script (about 12 minutes + Q&A)

### Part A: the product (6 minutes)

**A1. Problem (30 s).** "Group meetings produce decisions and tasks that get lost. Existing tools
need a bot in a Zoom call; we meet in person and on phones. MeetWise turns a recording or
transcript into notes where **every** decision and task is backed by a quote."

**A2. Sign in → Dashboard.** Point out the stat cards and recent meetings (the seeded backup meeting
is there).

**A3. New meeting.**
- Title: `Capstone sprint planning`. Date: **today** (14 Nov on demo day; dates more than one day ahead are refused, BR-07). Participants: `Priya, Ravi, Anita`.
- Upload the recording (Audio tab), or the `.txt` file (Transcript tab), or paste the text.
- Point out the limits (≤ 25 MB, ≤ 30 min) and the provider notice, then tick **consent** (required) → **Upload**.

**A4. Processing.** The stepper moves Uploaded → Transcribing → Analysing → Completed. With real
providers this takes about 1–2 minutes; use the time to show the architecture (section 5 cheat-sheet).
In demo mode it takes seconds.

**A5. Notes: the core message, "evidence or it didn't happen".**
- **Overview** and **Key points**.
- **Decisions:** "FastAPI + React/Vite" and "Supabase", each with a **quoted line**. Click a quote → the transcript scrolls to that line and highlights it.
  "The Firebase idea was a suggestion, so it is **not** listed as a decision."
- **Action items:**
  - "Ravi: API spec, **by Friday**." The due date is resolved **in code** from the meeting date (meeting on Sat 14 Nov → Fri 20 Nov), not by the AI.
  - "Update the slides." Owner **Not specified**, flagged **Needs review**. "MeetWise never invents an owner or a date."
  - "Anita: wireframes, *next week sometime*." Vague date, so the due date is empty and the item needs review.
- **Open questions.**
- The AI banner reminds users to check the notes.

**A6. Review and confirm.** Edit the slides task: owner `Anita`, due Monday, status *In progress* →
**Confirm**. Reload the page; the change persisted. Optionally use **Confirm all**.

**A7. Transcript tab.** Speakers and timestamps; search for "slides" (matches are highlighted).

**A8. Export.** **Download Markdown**: unconfirmed decisions are marked and the AI disclaimer is
included. Then **Print / PDF**.

**A9. My Tasks.** Every task across meetings, with inline status changes and filters.

### Part B: durability (1 minute)

**B1.** "Processing runs in a separate worker with a durable job queue. Let me stop it."

```bash
docker compose -f docker/docker-compose.yml stop worker
```

Upload the transcript again. The meeting waits in **Uploaded**, and nothing is lost.

```bash
docker compose -f docker/docker-compose.yml start worker
```

Within seconds the meeting completes. "Jobs survive crashes and restarts. Provider outages
retry automatically with backoff."

### Part C: trust and security (4–5 minutes)

**C1. One origin, strict browser policy.** Open DevTools → Network: every request goes to
`localhost:5173`. The response headers show a strict CSP (`connect-src 'self'`, Trusted Types),
COOP/COEP/CORP, `X-Frame-Options: DENY` and no server version. "There's nowhere else for a script
to send your data."

**C2. Users can't see each other's data.** In the second browser profile (guest), open the
presenter's meeting URL → **"We couldn't find that."** (404). "Row-level security in Postgres, plus
an ownership check in every API endpoint. We return 404, not 403, so we don't even confirm the
meeting exists."

**C3. Two-step verification (live).**
1. **Settings → Two-step verification → Set up.** Scan the QR code with your phone and enter the 6-digit code → **On**.
2. **Sign out**, then sign in with the password: you land on the **code step**, and the app stays locked until the code is entered.
3. "It's enforced by the API too: a password-only token gets *403 E-AUTH-05*." (Shown in `e2e/mfa-flow.cjs`.)
4. Enter the code from your phone → Dashboard. Optionally **turn it off** again in Settings.

**C4. Breached passwords.** In the guest profile, sign out → **Create account** with password
`password123456` → *"This password has appeared in a data breach."* Only the first 5 characters of
the password's SHA-1 hash leave the machine (k-anonymity). Needs internet; if offline, the check is
skipped by design (fails open).

**C5. Malware scanning** (only if started with `--scan`).

```bash
printf '%s' 'X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*' > ~/Desktop/eicar.txt
```

Upload `eicar.txt` as a transcript → *"This file was blocked by our malware scan."* "If the
scanner is down, uploads are refused, never stored unscanned."

**C6. Sessions.** "Sessions live only in this tab unless you tick *Keep me signed in*. Idle tabs
sign out after 30 minutes. Access tokens last 15 minutes and refresh tokens rotate."

**C7. Engineering evidence (30 s).** Show GitHub Actions on `develop`. Every push runs workflow
lint, a secrets scan of the full history, dependency audits, backend and frontend tests, database
RLS tests, the full container stack with `verify`, and OWASP ZAP scans (0 failures). Mention
`docs/security/2026-11-10-security-audit-v2.md`.

**C8. Close (30 s).** Roadmap: evaluation (F1 for extraction, WER for transcription), team
workspaces, a hosted Supabase project and the pilot. Privacy by design: consent, private storage,
paid API tiers with no training, deletion of meetings and accounts, DPDP-ready.

---

## 5. Q&A cheat-sheet

| Question | Answer |
| --- | --- |
| What if the AI makes something up? | Every decision and task needs a quote; quotes are checked against the transcript (fuzzy match ≥ 85). Unverified items, unknown owners and unknown dates are flagged *Needs review*, never filled in by code. |
| How are dates like "by Friday" handled? | Deterministically in `services/date_resolver.py` from the meeting date; the AI only returns the phrase and the evidence. |
| Prompt injection in a transcript? | Transcript text is untrusted data: delimited in the user message, never in the system prompt; output is schema-validated; AI text is rendered as plain text. The demo transcript contains an injection joke that has no effect. |
| Where is data stored? | Postgres (RLS on every table) and private storage under `{user_id}/…`; locally all in Docker volumes. Cloud: a Supabase project (same migrations). |
| Who can read my meeting? | Only you. The API runs as a least-privilege role with RLS; browser roles have no direct table access. |
| What does it cost? | Paid AssemblyAI + Gemini Flash; per-user rate limits on uploads, retries and exports cap spending. |
| What happens if a provider is down? | Automatic retries with backoff (30 s, 2 min, 8 min); then the meeting shows an FSD error with **Retry**. |
| Architecture? | React SPA → nginx (single origin) → FastAPI → Postgres; a separate worker runs a durable job queue; GoTrue for auth; storage API for files. `docs/08-technical-design.md` §10. |

---

## 6. Backup plan

| Problem during the demo | Do this |
| --- | --- |
| Real provider slow or failing | Open the **seeded backup meeting** from the dashboard and continue from A5. |
| No internet | Demo mode still runs end to end (simulated results, clearly labelled); skip C4. |
| Browser asks you to sign in again in a new tab | Expected: sessions are tab-scoped. Sign in with **Keep me signed in** ticked, or stay in one tab. |
| App won't start | `./meetwise up` again (prints the logs of any failing service); else play the backup video. |
| Lost the MFA phone mid-demo | Remove the factor (see troubleshooting), then sign in with the password. |

---

## 7. Troubleshooting

| Symptom | Fix |
| --- | --- |
| `Cannot connect to the Docker daemon` | Start Docker Desktop and wait until it says *running*. |
| `port is already allocated` (5173, 8000, 54321–54324) | Stop the other program using it, or `./meetwise down` an older copy. |
| A service is *unhealthy* | `./meetwise up` prints its last log lines; `./meetwise logs <service>` follows them. |
| Behind a corporate proxy, the build fails on TLS | Put the proxy CA in `docker/ca-bundle.local.crt` and run `CA_BUNDLE=./ca-bundle.local.crt ./meetwise up`. |
| Meeting fails with *We couldn't generate notes* (E-AI-01) | `./meetwise check-ai` runs the real AI step on the demo script and prints the cause (API error such as an invalid key, finish reason like MAX_TOKENS or SAFETY, or the schema fields that failed). Add `--show-output` to see the raw reply. The worker log has the same details: `./meetwise logs worker`. |
| `503 UNAVAILABLE … high demand` from Gemini | Temporary overload at Google. Uploaded meetings retry automatically (30 s, 2 min, 8 min). To pick another model now: `./meetwise check-ai --list-models`, try one with `./meetwise check-ai --model <name>`, then set `LLM_MODEL=<name>` in `backend/.env` and run `./meetwise up`. Keep the seeded backup meeting ready. |
| `gemini free tier` in the logs (*GEMINI_TIER=paid but the key is on the free tier*) | The key's Google project has no billing. For the MVP demo set `GEMINI_TIER=free` in `backend/.env` (AI-03) and run `./meetwise up`: the New Meeting and Privacy pages then say the content goes to Gemini's free tier. Use the demo script or consented recordings only. When one account's free quota runs out, put another key in `GEMINI_API_KEY` and run `./meetwise up`. |
| Demo-mode banner still shown with keys set | Check `STT_PROVIDER`/`LLM_PROVIDER` in `backend/.env`, then `./meetwise up`. |
| Certificate warning on https://localhost:5443 | Install mkcert, run `mkcert -install`, then `./meetwise cert` and `./meetwise up`. |
| ClamAV stays *starting* | The first start downloads signatures; wait up to 5 minutes. `./meetwise up --no-scan` to drop it. |
| Locked out by MFA (lost phone) | `docker compose -f docker/docker-compose.yml exec db psql -U postgres -c "delete from auth.mfa_factors where user_id = (select id from auth.users where email = 'presenter@example.test')"` |
| Password-reset or confirmation email | Open Mailpit: http://127.0.0.1:54324 |
| Start completely fresh | `./meetwise reset` (asks first; deletes all local users, meetings and files), then `./meetwise up`. |

After the demo: `./meetwise down` (keeps data) or `./meetwise reset` (wipes it).

---

## 8. Automated end-to-end checks (optional, before the demo)

With the stack running and Playwright installed (`npm i -g playwright && npx playwright install chromium`):

```bash
node e2e/full-flow.cjs /tmp/meetwise-e2e fixtures/transcripts/demo-sprint-planning.txt path/to/demo.mp3 "$PWD"
node e2e/auth-flows.cjs
node e2e/mfa-flow.cjs
```

Each prints `PASS …` lines and ends with "no console errors".
