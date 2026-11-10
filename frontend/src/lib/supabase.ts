import { createClient } from '@supabase/supabase-js'

// supabase-js is used ONLY for auth (session/JWT). All data goes through our API.
// An empty VITE_SUPABASE_URL means "same origin": the web server proxies /auth/v1 (Docker stack).
const configuredUrl = import.meta.env.VITE_SUPABASE_URL
export const SUPABASE_URL =
  configuredUrl === undefined ? 'http://127.0.0.1:54321' : configuredUrl || window.location.origin

export const supabase = createClient(
  SUPABASE_URL,
  import.meta.env.VITE_SUPABASE_ANON_KEY ?? 'missing-anon-key',
  { auth: { persistSession: true, autoRefreshToken: true } },
)
