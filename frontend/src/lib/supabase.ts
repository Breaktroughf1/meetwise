import { createClient } from '@supabase/supabase-js'
import { authStorage } from './authStorage'

// supabase-js is used ONLY for auth (session/JWT). All data goes through our API.
// An empty VITE_SUPABASE_URL means "same origin": the web server proxies /auth/v1 (Docker stack).
const configuredUrl = import.meta.env.VITE_SUPABASE_URL
export const SUPABASE_URL =
  configuredUrl === undefined ? 'http://127.0.0.1:54321' : configuredUrl || window.location.origin

// Public by design (RLS protects data); also sent with direct uploads to Supabase storage (DD-02).
export const SUPABASE_ANON_KEY = import.meta.env.VITE_SUPABASE_ANON_KEY ?? 'missing-anon-key'

export const supabase = createClient(
  SUPABASE_URL,
  SUPABASE_ANON_KEY,
  // Tab-scoped unless the user chose "Keep me signed in" (lib/authStorage.ts, RR-7).
  { auth: { persistSession: true, autoRefreshToken: true, storage: authStorage } },
)
