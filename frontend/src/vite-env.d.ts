/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string
  readonly VITE_SUPABASE_URL: string
  readonly VITE_SUPABASE_ANON_KEY: string
  readonly VITE_SENTRY_DSN?: string
  readonly VITE_GOOGLE_AUTH?: string
  readonly VITE_GRIEVANCE_NAME?: string
  readonly VITE_GRIEVANCE_EMAIL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
