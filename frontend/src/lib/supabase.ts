import { createClient } from '@supabase/supabase-js'

// supabase-js is used ONLY for auth (session/JWT). All data goes through our API.
export const supabase = createClient(
  import.meta.env.VITE_SUPABASE_URL ?? 'http://127.0.0.1:54321',
  import.meta.env.VITE_SUPABASE_ANON_KEY ?? 'missing-anon-key',
  { auth: { persistSession: true, autoRefreshToken: true } },
)
