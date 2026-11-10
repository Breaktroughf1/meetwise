-- Read-only post-deploy checks for a Supabase project (follow-up R-9).
-- Run in the Supabase SQL editor (or psql) after `supabase db push`.
-- Every row returned is a problem; an empty result means all checks passed.

with expected_tables(name) as (
  values ('profiles'), ('meetings'), ('transcript_segments'), ('analyses'), ('decisions'),
         ('action_items'), ('jobs'), ('deletion_log'), ('rate_limit_hits')
)
select 'missing table' as problem, name as detail
from expected_tables e
where to_regclass('public.' || e.name) is null

union all
select 'RLS disabled', c.relname
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity

union all
select 'browser role has table access', r.rolname || ' on ' || c.relname
from pg_class c join pg_namespace n on n.oid = c.relnamespace
cross join (values ('anon'), ('authenticated')) r(rolname)
where n.nspname = 'public' and c.relkind = 'r'
  and (has_table_privilege(r.rolname, c.oid, 'SELECT')
       or has_table_privilege(r.rolname, c.oid, 'INSERT')
       or has_table_privilege(r.rolname, c.oid, 'UPDATE')
       or has_table_privilege(r.rolname, c.oid, 'DELETE'))

union all
select 'API role missing', 'meetwise_api'
where not exists (select 1 from pg_roles where rolname = 'meetwise_api')

union all
select 'API role cannot use owner policies', 'meetwise_api is not a member of authenticated'
where exists (select 1 from pg_roles where rolname = 'meetwise_api')
  and not pg_has_role('meetwise_api', 'authenticated', 'MEMBER')

union all
select 'API role can bypass RLS', 'meetwise_api'
from pg_roles where rolname = 'meetwise_api' and (rolbypassrls or rolsuper)

union all
select 'file_path owner constraint missing', 'meetings_file_path_owner_prefix'
where not exists (select 1 from pg_constraint where conname = 'meetings_file_path_owner_prefix')

union all
select 'rate limit function callable by browser role', r.rolname
from (values ('anon'), ('authenticated')) r(rolname)
where to_regprocedure('public.take_rate_limit(text,int,int)') is not null
  and has_function_privilege(r.rolname, 'public.take_rate_limit(text,int,int)', 'EXECUTE')

union all
select 'storage bucket missing or public', 'meeting-audio'
where not exists (select 1 from storage.buckets where id = 'meeting-audio' and public = false)

union all
select 'browser-role storage policy present', policyname
from pg_policies where schemaname = 'storage' and tablename = 'objects'
  and policyname like 'meeting_audio_owner_%'

union all
select 'account function callable by browser role', r.rolname || ' -> ' || f.fn
from (values ('anon'), ('authenticated')) r(rolname)
cross join (values ('public.delete_account(uuid)'), ('public.user_id_by_email(text)')) f(fn)
where to_regprocedure(f.fn) is not null and has_function_privilege(r.rolname, f.fn, 'EXECUTE')

union all
select 'API login role missing', 'meetwise_app'
where not exists (select 1 from pg_roles where rolname = 'meetwise_app')

union all
select 'API login role too powerful', rolname
from pg_roles where rolname = 'meetwise_app' and (rolsuper or rolbypassrls or rolcreaterole or rolcreatedb)

union all
select 'signup trigger missing', 'on_auth_user_created'
where not exists (select 1 from pg_trigger where tgname = 'on_auth_user_created');
