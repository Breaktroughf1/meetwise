-- S-01 / audit v5: the sign-up trigger copied display_name and privacy_notice_version from the
-- user's own sign-up metadata with no length limit, so a client calling the Auth API directly
-- could bypass the form's caps. Trim and cap both in the trigger, and enforce the caps in the
-- table so no other path can store longer values. 80 matches the Settings form (PATCH /api/me).

update public.profiles set display_name = left(btrim(display_name), 80)
  where display_name is not null and char_length(display_name) > 80;
update public.profiles set display_name = null where btrim(display_name) = '';
update public.profiles set privacy_notice_version = left(privacy_notice_version, 32)
  where char_length(privacy_notice_version) > 32;

alter table public.profiles
  add constraint profiles_display_name_len check (char_length(display_name) <= 80),
  add constraint profiles_notice_version_len check (char_length(privacy_notice_version) <= 32);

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
    nullif(left(btrim(new.raw_user_meta_data ->> 'display_name'), 80), ''),
    now(),
    left(coalesce(nullif(btrim(new.raw_user_meta_data ->> 'privacy_notice_version'), ''), 'v0.1'), 32)
  );
  return new;
end $$;
