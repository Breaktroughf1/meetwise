# syntax=docker/dockerfile:1.7@sha256:a57df69d0ea827fb7266491f2813635de6f17269be881f696fbfdf2d83dda33e
# MeetWise web image: static production build served by unprivileged nginx.
# Optional build secret `ca_bundle`: see backend/Dockerfile.
FROM node:24-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS build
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
ARG VITE_GOOGLE_AUTH="false"
RUN pnpm build

FROM nginxinc/nginx-unprivileged:1.31-alpine@sha256:b5047b9b76845eac124358373c6852377c52e4b05834a47647e955dd91cb8f1e
COPY frontend/nginx/default.conf.template frontend/nginx/meetwise-locations.inc.template /etc/nginx/templates/
COPY --from=build /web/dist /usr/share/nginx/html
# Auth email templates (DD-06), read by the local auth service; no secrets in them.
COPY supabase/templates /usr/share/nginx/email-templates
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=3s --retries=20 CMD wget -qO- http://127.0.0.1:8080/ >/dev/null || exit 1
