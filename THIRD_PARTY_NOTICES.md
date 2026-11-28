# Third-party notices

MeetWise is licensed under the GNU Affero General Public License v3.0 only (`AGPL-3.0-only`, see
[`LICENSE`](LICENSE)). It builds on the open-source work below; each keeps its own licence. All of
them are compatible with AGPL-3.0. Full dependency lists are in `backend/uv.lock` and
`frontend/pnpm-lock.yaml`.

## AI models (downloaded at run time, not stored in this repository)

| Model | Used for | Licence |
| --- | --- | --- |
| OpenAI Whisper `large-v3-turbo` (CTranslate2 conversion via faster-whisper) | Local speech-to-text | MIT |
| `pyannote/speaker-diarization-community-1` | Local speaker detection (optional) | CC BY 4.0. Gated: each user accepts its terms on Hugging Face; attribution: pyannote.audio, Hervé Bredin and contributors |
| Qwen2.5-7B-Instruct (`qwen2.5:7b-instruct-q4_K_M` via Ollama) | Local note generation | Apache-2.0 |
| `nomic-embed-text` (via Ollama) | Local semantic search | Apache-2.0 |

Optional cloud providers (AssemblyAI, Google Gemini) are services under their own terms; they are
off by default.

## Main libraries

| Component | Licence |
| --- | --- |
| FastAPI, Pydantic, SQLAlchemy, Uvicorn, PyJWT, RapidFuzz, python-docx | MIT |
| faster-whisper, CTranslate2 | MIT |
| pyannote.audio and the pyannote packages | MIT |
| PyTorch, torchaudio | BSD-3-Clause |
| torchcodec, PyAV, NumPy | BSD-3-Clause (NumPy also bundles 0BSD, MIT, Zlib and CC0 parts) |
| ReportLab | BSD |
| asyncpg, google-genai | Apache-2.0 |
| Sentry SDK | MIT |
| certifi, tqdm | MPL-2.0 (tqdm also MIT) |
| React, React Router, Vite, Tailwind CSS, TanStack Query, React Hook Form, Zod, supabase-js | MIT |
| Lucide icons | ISC |

## Services in the Docker stack (separate containers, run unmodified)

| Image | Licence |
| --- | --- |
| Supabase Auth (GoTrue) | MIT |
| Supabase Storage API | Apache-2.0 |
| Kong Gateway | Apache-2.0 |
| PostgreSQL, pgvector | PostgreSQL Licence |
| nginx (unprivileged) | BSD-2-Clause |
| Mailpit (local email catcher) | MIT |
| ClamAV (optional malware scanning) | GPL-2.0 |
| Ollama (runs on the host) | MIT |
