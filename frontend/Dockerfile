# syntax=docker/dockerfile:1.7@sha256:a57df69d0ea827fb7266491f2813635de6f17269be881f696fbfdf2d83dda33e
# MeetWise web image: static production build served by unprivileged nginx.
# Optional build secret `ca_bundle`: see backend/Dockerfile.
FROM node:22-alpine@sha256:0e1754758c2df4cfa3e68d59e2e1b7374bb7fd9ea6328eaaacf15cc934af8202 AS build
WORKDIR /web
COPY frontend/package.json frontend/pnpm-lock.yaml ./
RUN --mount=type=secret,id=ca_bundle,required=false \
    if [ -s /run/secrets/ca_bundle ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/ca_bundle; fi; \
    corepack enable && corepack prepare pnpm@10.28.0 --activate && pnpm install --frozen-lockfile
COPY frontend/ ./
# Public values only (the anon key is public by design; RLS and the API protect data).
# Empty API/auth URLs = same origin: nginx serves the SPA and proxies /api and /auth/v1.
ARG VITE_API_BASE_URL
ARG VITE_SUPABASE_URL
ARG VITE_SUPABASE_ANON_KEY
ARG VITE_SENTRY_DSN=""
RUN pnpm build

FROM nginxinc/nginx-unprivileged:1.27-alpine@sha256:65e3e85dbaed8ba248841d9d58a899b6197106c23cb0ff1a132b7bfe0547e4c0
COPY frontend/nginx/default.conf.template frontend/nginx/meetwise-locations.inc.template /etc/nginx/templates/
COPY --from=build /web/dist /usr/share/nginx/html
# Auth email templates (DD-06), read by the local auth service; no secrets in them.
COPY supabase/templates /usr/share/nginx/email-templates
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=3s --retries=20 CMD wget -qO- http://127.0.0.1:8080/ >/dev/null || exit 1
