# Local stack (Docker)

Everything runs locally: `./meetwise up` from the repository root builds and starts all services.
Auth and storage use the open-source Supabase components, so a hosted Supabase project can replace
them later by changing `.env` values only.

| Service | Image | Purpose | Host port |
| --- | --- | --- | --- |
| `db` | `pgvector/pgvector:0.8.1-pg16` | Postgres + pgvector with Supabase roles (`anon`, `authenticated`, `service_role`, …) | `127.0.0.1:54322` |
| `auth` | `supabase/gotrue:v2.197.0` | Supabase Auth (email/password; email confirmation **on**) | via gateway |
| `storage` | `supabase/storage-api:v1.95.0` | File storage (Docker volume). Not public: only the API reaches it | `127.0.0.1:54323` (dev) |
| `gateway` | `kong:3.9.4` | Auth only (`/auth/v1`), rate-limited per client IP, admin API blocked. The browser reaches it through `web` | `127.0.0.1:54321` (tooling) |
| `api` | `meetwise-api:local` (built) | FastAPI, non-root, read-only filesystem, no capabilities. The browser reaches it through `web` | `127.0.0.1:8000` (tooling) |
| `worker` | `meetwise-api:local` | Durable job worker (`python -m app.worker`): transcription and analysis from the `jobs` queue; restarts never lose work | — |
| `web` | `meetwise-web:local` (built) | **The app's single origin:** production build on unprivileged nginx (CSP + Trusted Types) that proxies `/api/` and `/auth/v1/` | `127.0.0.1:5173` (+ `5443` with `--https`) |
| `migrate` | `postgres:16-alpine` | Applies `supabase/migrations/*.sql` once each, then exits | — |
| `mailpit` | `axllent/mailpit:v1.33` (MIT) | Catches confirmation and password-reset emails | `127.0.0.1:54324` |

## First run

```bash
./meetwise up       # runs docker/gen_env.py once, then builds and starts everything
./meetwise verify
```

Behind a TLS-inspecting corporate proxy, put its CA certificates in `docker/ca-bundle.local.crt`
(git-ignored) and run `CA_BUNDLE=./ca-bundle.local.crt ./meetwise up`.

`gen_env.py` generates a random JWT secret, the anon/service-role keys signed with it and a
Postgres password. It never prints them. The `.env` files are git-ignored.

## Single origin and HTTPS

The browser only ever talks to `http://localhost:5173`: nginx in `web` serves the app and forwards
`/api/…` to the API and `/auth/v1/…` to the auth gateway. The CSP therefore allows `connect-src 'self'`
only, and the API and auth ports are needed by tooling (`verify`, tests) only.

```bash
./meetwise up --https   # also serve https://localhost:5443 (remembered for later commands)
./meetwise up --http    # back to plain HTTP only
./meetwise cert         # recreate the certificate
```

The certificate lives in `docker/certs/` (git-ignored). With [mkcert](https://github.com/FiloSottile/mkcert)
installed (`mkcert -install` once), browsers trust it; otherwise a self-signed certificate is made
and the browser warns once. HSTS is not sent on localhost (it would force HTTPS on every local port).

## Malware scanning (optional)

```bash
./meetwise up --scan      # adds ClamAV; uploads are scanned before they are stored or parsed
./meetwise up --no-scan   # back to no scanning
```

Infected files are refused with E-UPL-06. While scanning is on the API **fails closed**: if ClamAV
is down, uploads are refused (E-GEN-04) rather than stored unscanned. ClamAV needs about 1.5 GB of
RAM; its signature database is kept in the `clamav-db` volume and refreshed by `freshclam`.
Quick check: upload a `.txt` file containing the standard EICAR test string.

## Local speech-to-text (faster-whisper)

With `STT_PROVIDER=faster-whisper` the worker transcribes recordings itself, with no cloud calls.
- **First recording:** the model (`FASTER_WHISPER_MODEL`, default `large-v3-turbo`, about 1.6 GB) is
  downloaded once into the `whisper-models` volume. After that it runs offline. For an air-gapped
  machine, copy a Hugging Face cache containing the model into that volume first.
- **GPU or CPU:** by default the worker transcribes on the CPU (`int8`). For an NVIDIA GPU, run
  `./meetwise up --gpu` (remembered; `--no-gpu` turns it off). This rebuilds the image with the CUDA 12
  cuBLAS and cuDNN 9 libraries (about 1.3 GB, from PyPI) and gives the worker the GPU. On start it
  prints how many GPUs the worker sees. If it sees none, it warns and uses the CPU.

  GPU mode needs, on the host:
  1. **The NVIDIA driver** (`nvidia-smi` works). Version 525 or newer is enough for CUDA 12.
  2. **The NVIDIA Container Toolkit**, so Docker can pass the GPU into containers. On Debian or Ubuntu,
     add NVIDIA's repository (see "Installing the NVIDIA Container Toolkit" in NVIDIA's docs), then:

     ```bash
     sudo apt-get install -y nvidia-container-toolkit
     sudo nvidia-ctk runtime configure --runtime=docker
     sudo systemctl restart docker
     ```
  3. **A check:** `docker run --rm --gpus all ubuntu nvidia-smi` lists your GPU.

  `large-v3-turbo` with `int8_float16` uses about 1.2 GB of VRAM, so it fits next to Ollama's
  `qwen2.5:7b` (about 5 GB) on an 8 GB card.
- **Expected log line:** `[W:onnxruntime …] Failed to persist telemetry device ID; using an in-memory
  identifier`. This is harmless and intended. The worker's filesystem is read-only, so onnxruntime
  (used by faster-whisper's voice filter) cannot save a device ID or its telemetry database. Its
  telemetry events are switched off, and with no writable folder nothing is kept between restarts.
- **Check what happened:** `./meetwise logs worker`. A failed load is logged as
  "failed to load faster-whisper model" with the reason; the meeting shows E-STT-01.

### Speaker detection (optional)

faster-whisper writes down the words but not who said them; every line is "Speaker 1". To label
speakers locally ("Speaker 1", "Speaker 2"…, which you can rename on the meeting), run
`./meetwise up --diarize`. It is remembered; `--no-diarize` turns it off, and it works with or
without `--gpu`.
- **What it adds:** [pyannote.audio](https://github.com/pyannote/pyannote-audio) (MIT) and PyTorch
  (BSD-3-Clause).
  - **Without `--gpu`:** the CPU build of PyTorch, about 1 GB more in the image. Speaker detection
    runs on the CPU and adds time that depends on the CPU and the recording length.
  - **With `--gpu`:** the CUDA 12.6 build of PyTorch, about 4 GB in place of the 1.3 GB GPU
    libraries. Speaker detection runs on the GPU too, and faster-whisper uses PyTorch's cuBLAS 12.6
    and cuDNN 9 instead of the 12.4 ones. CUDA 12.6 is the oldest CUDA build of the PyTorch version
    pyannote needs; it runs on driver 525 or newer (CUDA minor-version compatibility). `up` prints
    "speaker detection runs on the GPU too". The model uses roughly 1 GB more VRAM; if the GPU runs
    out of memory (for example next to Ollama on an 8 GB card), that recording's speaker detection
    is retried on the CPU. `DIARIZATION_DEVICE=cpu` in `backend/.env` keeps it on the CPU.

  Check the time with `./meetwise check-stt` on a typical recording.
- **Slow or dropped downloads:** the build waits up to 10 minutes per file and retries 10 times.
  Finished downloads are kept in Docker's build cache, so after a failure just run `./meetwise up`
  again and it resumes with what is missing (`docker builder prune` frees that cache).
- **One-time model download:** the model (`pyannote/speaker-diarization-community-1`, CC BY 4.0) is
  gated.
  1. Sign in at huggingface.co and accept the model's terms on its page.
  2. Create a read token.
  3. Put it in `backend/.env` as `HF_TOKEN=…`.

  Then run `./meetwise fetch-models` once while online. It downloads the speech and speaker models
  into the `whisper-models` volume and reports any access problem. After that everything runs offline,
  including with `AIRGAPPED=true`, and the token can be removed. With `AIRGAPPED=true` the worker
  itself never contacts Hugging Face, so fetch the models first or speaker detection falls back to one
  speaker (`LocalEntryNotFoundError` in the log).
- **Privacy:** pyannote's usage telemetry is switched off (`PYANNOTE_METRICS_ENABLED=false`). Audio
  never leaves the machine.
- **If it fails** (no token, no network, model missing), the meeting is still transcribed with one
  speaker, and the worker logs "speaker detection failed" with the error type.

## Running the backend tests against the stack

Integration tests use the stack's database. Stop the `worker` first, because it would claim the
jobs the tests create. The suite refuses to start while it is running:

```bash
docker compose -f docker/docker-compose.yml stop worker
cd backend && uv run pytest
docker compose -f docker/docker-compose.yml start worker
```

## Everyday commands

```bash
docker compose -f docker/docker-compose.yml up -d          # start
docker compose -f docker/docker-compose.yml up migrate     # apply new migrations
docker compose -f docker/docker-compose.yml down           # stop (keeps data)
docker compose -f docker/docker-compose.yml down -v        # reset: wipes DB and storage volumes
```

## Email confirmation (DD-06)

Confirmation is **on**. After signing up, open Mailpit at http://127.0.0.1:54324 and click
**Confirm my email**; the link signs you in. Signing in before confirming shows E-AUTH-02 with
**Resend link**. The emails use the templates in `supabase/templates/` (served to the local auth
service by the web image).

To skip confirmation while developing:

```bash
echo "MAILER_AUTOCONFIRM=true" >> docker/.env && ./meetwise up
```

Remove the line and run `./meetwise up` again to switch it back on.

## Moving to a real Supabase project

1. Apply the migrations: `supabase link --project-ref <ref>` then `supabase db push`, or paste them in the SQL editor.
2. In the dashboard: Auth → keep "Confirm email" on with custom SMTP; check the `meeting-audio` bucket is private.
3. Put the project URL, anon key, service-role key, JWT secret and pooled `DATABASE_URL` in `backend/.env`
   and the URL + anon key in `frontend/.env`.

## Differences from Supabase cloud (local only)

- `docker/db/init/00-supabase-roles.sql` recreates the roles, schemas and default grants a Supabase project has.
- `scripts/migrate.sh` grants the API roles access to `storage` tables, as Supabase cloud does (RLS still applies).
- No PostgREST, Realtime or Studio: the app only uses Auth and Storage from Supabase (CLAUDE.md "Stack").
