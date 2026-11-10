-- Follow-up R-3 (security audit 2026-11-09): the browser never reads or writes tables directly
-- (supabase-js is used for auth only; all data goes through our API). Signed-in users could
-- still write their own rows through Supabase's REST API, bypassing API rules (e.g. meeting
-- status, retry attempts). The API now assumes a dedicated role, and direct table access for
-- anon/authenticated is revoked. RLS still applies to the API role.

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'meetwise_api') then
    create role meetwise_api nologin inherit;
  end if;
end $$;

-- Membership in authenticated: the owner policies (TO authenticated) apply to the API role and it
-- can use auth.uid(). It cannot bypass RLS. The API's connection user switches to it per request.
grant authenticated to meetwise_api;
grant meetwise_api to postgres;

grant usage on schema public to meetwise_api;
grant select, insert, update, delete on
  public.profiles, public.meetings, public.transcript_segments,
  public.analyses, public.decisions, public.action_items
  to meetwise_api;
grant usage, select on sequence public.transcript_segments_id_seq to meetwise_api;
-- jobs and deletion_log: no grants (background/service connection only).

-- No direct table access from the browser roles (Supabase REST API).
revoke all on all tables in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;
alter default privileges in schema public revoke all on tables from anon, authenticated;
alter default privileges in schema public revoke all on sequences from anon, authenticated;
