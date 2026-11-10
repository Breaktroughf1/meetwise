-- Security audit v2 (SA2-08): GoTrue enables RLS on auth.users, so the direct DELETE granted to
-- meetwise_app in 20261110000005 silently affected no rows (account deletion appeared to work but
-- left the login in place). Replace the direct grants with two narrow SECURITY DEFINER functions
-- (fixed search_path, schema-qualified names), executable only by the API login role.

revoke select (id, email) on auth.users from meetwise_app;
revoke delete on auth.users from meetwise_app;

create or replace function public.delete_account(p_user_id uuid)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
begin
  -- Cascades to auth sessions/identities and public.profiles -> meetings -> all notes.
  delete from auth.users where id = p_user_id;
  return found;
end $$;

create or replace function public.user_id_by_email(p_email text)
returns uuid
language sql
stable
security definer
set search_path = ''
as $$
  select id from auth.users where lower(email) = lower(p_email) limit 1
$$;

revoke all on function public.delete_account(uuid) from public, anon, authenticated;
revoke all on function public.user_id_by_email(text) from public, anon, authenticated;
grant execute on function public.delete_account(uuid) to meetwise_app;
grant execute on function public.user_id_by_email(text) to meetwise_app;
