-- Follow-up R-1 (security audit 2026-11-09): shared rate limits so they hold across API
-- instances and restarts. Keys are "<action>:<user uuid>" (no personal data). Service-only.

create table public.rate_limit_hits (
  id bigserial primary key,
  key text not null check (char_length(key) <= 100),
  hit_at timestamptz not null default now()
);
create index rate_limit_hits_key_time_idx on public.rate_limit_hits (key, hit_at);
alter table public.rate_limit_hits enable row level security;   -- no policies: no client access

-- Atomically check and record one hit. Returns 0 when allowed, otherwise the seconds to wait.
create or replace function public.take_rate_limit(p_key text, p_limit int, p_window_s int)
returns int
language plpgsql
set search_path = public
as $$
declare
  window_start timestamptz := now() - make_interval(secs => p_window_s);
  hits int;
  oldest timestamptz;
begin
  perform pg_advisory_xact_lock(hashtextextended(p_key, 0));   -- serialise per key
  delete from rate_limit_hits where key = p_key and hit_at <= window_start;
  select count(*), min(hit_at) into hits, oldest from rate_limit_hits where key = p_key;
  if hits >= p_limit then
    return greatest(1, ceil(extract(epoch from (oldest - window_start)))::int);
  end if;
  insert into rate_limit_hits (key) values (p_key);
  return 0;
end $$;

-- Functions are executable by PUBLIC by default and Supabase exposes them over REST: lock it down.
revoke all on function public.take_rate_limit(text, int, int) from public, anon, authenticated;
revoke all on table public.rate_limit_hits from anon, authenticated;
