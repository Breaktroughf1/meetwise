# syntax=docker/dockerfile:1.7@sha256:a57df69d0ea827fb7266491f2813635de6f17269be881f696fbfdf2d83dda33e
# MeetWise API image. Build context: repository root (docker/docker-compose.yml).
# Optional build secret `ca_bundle`: extra CA certificates for networks with a TLS-inspecting
# proxy. It is only mounted while downloading and never stored in the image.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build
# STT_GPU=1 (./meetwise up --gpu) adds the CUDA 12 cuBLAS and cuDNN 9 libraries (~1.3 GB) that
# faster-whisper needs on an NVIDIA GPU. Without them it transcribes on the CPU.
ARG STT_GPU=0
# STT_DIARIZE=1 (./meetwise up --diarize) adds local speaker detection: pyannote.audio on the CPU
# build of PyTorch (~1 GB, from PyPI and download.pytorch.org). With STT_GPU=1 as well it uses the
# CUDA 12.6 build of PyTorch instead (~4 GB), whose CUDA libraries faster-whisper shares.
ARG STT_DIARIZE=0
# Large wheels (CUDA PyTorch ~1 GB) on slow links: longer timeouts and more retries.
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    UV_HTTP_CONNECT_TIMEOUT=60 UV_HTTP_TIMEOUT=600 UV_HTTP_RETRIES=10
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
# The uv download cache is kept between builds (not in the image), so a failed or repeated build
# does not download finished packages again.
RUN --mount=type=secret,id=ca_bundle,required=false \
    --mount=type=cache,id=meetwise-uv,target=/root/.cache/uv \
    if [ -s /run/secrets/ca_bundle ]; then export PIP_CERT=/run/secrets/ca_bundle SSL_CERT_FILE=/run/secrets/ca_bundle; fi; \
    pip install --no-cache-dir uv==0.11.32 \
 && uv sync --frozen --no-dev --no-install-project $(case "$STT_GPU$STT_DIARIZE" in 11) echo --extra diarization-gpu ;; 10) echo --extra gpu ;; 01) echo --extra diarization ;; esac)

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN useradd --system --uid 10001 --home /app --shell /usr/sbin/nologin app \
 && mkdir -p /models && chown app:app /models
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY backend/app ./app
COPY backend/scripts ./scripts
# ORT_DISABLE_TELEMETRY / HF_HUB_DISABLE_TELEMETRY: no library telemetry (zero data egress).
# HF_HOME: where faster-whisper keeps downloaded speech models (a volume on the worker).
# LD_LIBRARY_PATH: where CTranslate2 finds the pip-installed CUDA libraries (absent without STT_GPU).
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HOME=/models PYANNOTE_METRICS_ENABLED=false \
    ORT_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_TELEMETRY=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    LD_LIBRARY_PATH=/app/.venv/lib/python3.12/site-packages/nvidia/cublas/lib:/app/.venv/lib/python3.12/site-packages/nvidia/cudnn/lib:/app/.venv/lib/python3.12/site-packages/nvidia/cuda_nvrtc/lib
USER app
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --retries=30 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2).status == 200 else 1)"
# --no-access-log: uvicorn would log full URLs incl. query strings (search terms, names);
# the app writes its own path-only access log.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header", "--no-access-log"]
