-- Security audit v2 (SA2-01): the API connected as the database superuser. A compromise of the
-- API process would then mean full control of the database (and COPY ... PROGRAM). The API now
-- logs in as meetwise_app: no superuser, no BYPASSRLS, only the privileges it needs.
--   * user requests:      SET LOCAL ROLE meetwise_api (RLS owner policies apply)
--   * background work:    as meetwise_app, via explicit "service" policies below
-- LOGIN and the password are set per environment (docker/scripts/migrate.sh locally, the
-- Supabase SQL editor in the cloud), never in a migration.

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'meetwise_app') then
    create role meetwise_app nologin noinherit nosuperuser nocreatedb nocreaterole nobypassrls;
  end if;
end $$;

grant meetwise_api to meetwise_app;               -- allows SET ROLE meetwise_api
grant usage on schema public to meetwise_app;

grant select, insert, update, delete on
  public.profiles, public.meetings, public.transcript_segments, public.analyses,
  public.decisions, public.action_items, public.rate_limit_hits
  to meetwise_app;
grant select, insert on public.deletion_log to meetwise_app;
grant usage, select on sequence
  public.transcript_segments_id_seq, public.deletion_log_id_seq, public.rate_limit_hits_id_seq
  to meetwise_app;
grant execute on function public.take_rate_limit(text, int, int) to meetwise_app;

-- Service policies: background processing works on any meeting by id. They apply only while
-- the session runs AS meetwise_app, not after SET ROLE meetwise_api.
do $$
declare t text;
begin
  foreach t in array array['profiles','meetings','transcript_segments','analyses','decisions',
                           'action_items','rate_limit_hits','deletion_log'] loop
    execute format('drop policy if exists %I on public.%I', t || '_service', t);
    execute format(
      'create policy %I on public.%I for all to meetwise_app using (true) with check (true)',
      t || '_service', t);
  end loop;
end $$;

-- Storage: read object names of the app bucket (account deletion sweeps a user's folder).
grant usage on schema storage to meetwise_app;
grant select on storage.objects to meetwise_app;
drop policy if exists meeting_audio_service_select on storage.objects;
create policy meeting_audio_service_select on storage.objects for select to meetwise_app
  using (bucket_id = 'meeting-audio');

-- Auth: look up a user by email (seed script) and delete an account (AUTH-05).
grant usage on schema auth to meetwise_app;
grant select (id, email) on auth.users to meetwise_app;
grant delete on auth.users to meetwise_app;
