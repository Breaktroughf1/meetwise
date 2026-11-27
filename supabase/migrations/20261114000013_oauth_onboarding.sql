-- AUTH-06 (M5): sign in with Google. An OAuth sign-up carries no 18+ confirmation, so instead of
-- rejecting it the profile is created later, when the user confirms on the Welcome step
-- (complete_onboarding). Email/password sign-ups still need the confirmation at sign-up.
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if coalesce((new.raw_user_meta_data ->> 'adult_confirmed')::boolean, false) is not true then
    if coalesce(new.raw_app_meta_data ->> 'provider', 'email') <> 'email' then
      return new;  -- OAuth: no profile until the Welcome step; the API refuses access until then
    end if;
    raise exception 'User must confirm they are 18 or older';
  end if;
  insert into public.profiles (id, display_name, is_adult_confirmed_at, privacy_notice_version)
  values (
    new.id,
    new.raw_user_meta_data ->> 'display_name',
    now(),
    coalesce(new.raw_user_meta_data ->> 'privacy_notice_version', 'v0.1')
  );
  return new;
end $$;

-- True when the caller has an account but no profile yet (OAuth sign-up before the Welcome step).
-- A deleted account has neither, so its tokens keep getting E-AUTH-04.
create or replace function public.needs_onboarding() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from auth.users u where u.id = (select auth.uid()))
     and not exists (select 1 from public.profiles p where p.id = (select auth.uid()))
$$;

-- The Welcome step: the user confirms they are 18 or older and accepts the privacy notice.
create or replace function public.complete_onboarding(p_notice_version text) returns boolean
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := (select auth.uid());
begin
  if uid is null or not exists (select 1 from auth.users where id = uid) then
    return false;
  end if;
  insert into public.profiles (id, display_name, is_adult_confirmed_at, privacy_notice_version)
  values (uid, null, now(), p_notice_version)
  on conflict (id) do nothing;
  return true;
end $$;

revoke all on function public.needs_onboarding() from public, anon, authenticated;
revoke all on function public.complete_onboarding(text) from public, anon, authenticated;
grant execute on function public.needs_onboarding(), public.complete_onboarding(text) to meetwise_api;
