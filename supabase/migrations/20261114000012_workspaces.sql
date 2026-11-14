-- TEAM-01..04 (M5): workspaces, members, invitations; workspace meetings; task owners linked to
-- members. RLS becomes "owner OR workspace member" for reading; writing stays with the meeting
-- owner, except that a workspace admin may delete a workspace meeting and the member a task is
-- linked to may update that task (the API limits that to its status).

create table if not exists public.workspaces (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(btrim(name)) between 1 and 80),
  created_by uuid references public.profiles (id) on delete set null,
  created_at timestamptz not null default now()
);

create table if not exists public.workspace_members (
  workspace_id uuid not null references public.workspaces (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  role text not null check (role in ('admin', 'member')),
  joined_at timestamptz not null default now(),
  primary key (workspace_id, user_id)
);
create index if not exists workspace_members_user on public.workspace_members (user_id);

-- Invitation links (TEAM-01): only a SHA-256 hash of the token is stored; 7-day expiry.
create table if not exists public.workspace_invites (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces (id) on delete cascade,
  email text not null check (email = lower(email) and char_length(email) between 3 and 254),
  token_hash text not null unique check (token_hash ~ '^[0-9a-f]{64}$'),
  invited_by uuid references public.profiles (id) on delete set null,
  expires_at timestamptz not null,
  accepted_at timestamptz,
  revoked_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists workspace_invites_workspace on public.workspace_invites (workspace_id);

alter table public.meetings
  add column if not exists workspace_id uuid references public.workspaces (id) on delete restrict;
create index if not exists meetings_workspace on public.meetings (workspace_id)
  where workspace_id is not null;

alter table public.action_items
  add column if not exists owner_user_id uuid references public.profiles (id) on delete set null;
create index if not exists action_items_owner_user on public.action_items (owner_user_id)
  where owner_user_id is not null;

-- ---------- Membership helpers (security definer: no recursive RLS) ----------
create or replace function public.is_workspace_member(ws uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.workspace_members
     where workspace_id = ws and user_id = (select auth.uid())
  )
$$;

create or replace function public.is_workspace_admin(ws uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.workspace_members
     where workspace_id = ws and user_id = (select auth.uid()) and role = 'admin'
  )
$$;

create or replace function public.can_view_meeting(mid uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.meetings m
     where m.id = mid
       and (m.user_id = (select auth.uid())
            or (m.workspace_id is not null and exists (
                  select 1 from public.workspace_members w
                   where w.workspace_id = m.workspace_id and w.user_id = (select auth.uid()))))
  )
$$;

create or replace function public.owns_meeting(mid uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.meetings m where m.id = mid and m.user_id = (select auth.uid()))
$$;

-- Create a workspace with the caller as its admin (TEAM-01).
create or replace function public.create_workspace(p_name text) returns uuid
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := (select auth.uid());
  ws uuid;
begin
  if uid is null then
    raise exception 'not authenticated';
  end if;
  insert into public.workspaces (name, created_by) values (btrim(p_name), uid) returning id into ws;
  insert into public.workspace_members (workspace_id, user_id, role) values (ws, uid, 'admin');
  return ws;
end $$;

-- Accept an invitation (TEAM-01): the caller's verified email must be the invited address, the
-- invite must be unused, unrevoked and unexpired, and the workspace below 20 members. Returns
-- the workspace id, or null when the invite cannot be used (one answer for every reason).
create or replace function public.accept_workspace_invite(p_token_hash text) returns uuid
language plpgsql volatile security definer set search_path = public as $$
declare
  uid uuid := (select auth.uid());
  claims jsonb := nullif(current_setting('request.jwt.claims', true), '')::jsonb;
  inv public.workspace_invites%rowtype;
begin
  if uid is null then
    return null;
  end if;
  select * into inv from public.workspace_invites
   where token_hash = p_token_hash and accepted_at is null and revoked_at is null
     and expires_at > now()
   for update;
  if not found or lower(coalesce(claims ->> 'email', '')) <> inv.email then
    return null;
  end if;
  if not exists (select 1 from public.workspace_members where workspace_id = inv.workspace_id and user_id = uid)
     and (select count(*) from public.workspace_members where workspace_id = inv.workspace_id) >= 20 then
    return null;
  end if;
  insert into public.workspace_members (workspace_id, user_id, role)
  values (inv.workspace_id, uid, 'member')
  on conflict (workspace_id, user_id) do nothing;
  update public.workspace_invites set accepted_at = now() where id = inv.id;
  return inv.workspace_id;
end $$;

revoke all on function public.is_workspace_member(uuid) from public, anon, authenticated;
revoke all on function public.is_workspace_admin(uuid) from public, anon, authenticated;
revoke all on function public.can_view_meeting(uuid) from public, anon, authenticated;
revoke all on function public.owns_meeting(uuid) from public, anon, authenticated;
revoke all on function public.create_workspace(text) from public, anon, authenticated;
revoke all on function public.accept_workspace_invite(text) from public, anon, authenticated;
grant execute on function public.is_workspace_member(uuid), public.is_workspace_admin(uuid),
  public.can_view_meeting(uuid), public.owns_meeting(uuid), public.create_workspace(text),
  public.accept_workspace_invite(text)
  to meetwise_api;

-- ---------- RLS ----------
alter table public.workspaces enable row level security;
alter table public.workspace_members enable row level security;
alter table public.workspace_invites enable row level security;

drop policy if exists workspaces_member_read on public.workspaces;
create policy workspaces_member_read on public.workspaces for select to authenticated
  using (public.is_workspace_member(id));
drop policy if exists workspaces_admin_update on public.workspaces;
create policy workspaces_admin_update on public.workspaces for update to authenticated
  using (public.is_workspace_admin(id)) with check (public.is_workspace_admin(id));

drop policy if exists members_read on public.workspace_members;
create policy members_read on public.workspace_members for select to authenticated
  using (public.is_workspace_member(workspace_id));
drop policy if exists members_admin_update on public.workspace_members;
create policy members_admin_update on public.workspace_members for update to authenticated
  using (public.is_workspace_admin(workspace_id)) with check (public.is_workspace_admin(workspace_id));
drop policy if exists members_remove on public.workspace_members;
create policy members_remove on public.workspace_members for delete to authenticated
  using (public.is_workspace_admin(workspace_id) or user_id = (select auth.uid()));

drop policy if exists invites_admin on public.workspace_invites;
create policy invites_admin on public.workspace_invites for all to authenticated
  using (public.is_workspace_admin(workspace_id))
  with check (public.is_workspace_admin(workspace_id) and invited_by = (select auth.uid()));

-- Meetings: members read; the owner writes; a workspace admin may delete.
drop policy if exists meetings_owner on public.meetings;
drop policy if exists meetings_read on public.meetings;
create policy meetings_read on public.meetings for select to authenticated
  using (user_id = (select auth.uid())
         or (workspace_id is not null and public.is_workspace_member(workspace_id)));
drop policy if exists meetings_insert on public.meetings;
create policy meetings_insert on public.meetings for insert to authenticated
  with check (user_id = (select auth.uid())
              and (workspace_id is null or public.is_workspace_member(workspace_id)));
drop policy if exists meetings_update on public.meetings;
create policy meetings_update on public.meetings for update to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid())
              and (workspace_id is null or public.is_workspace_member(workspace_id)));
drop policy if exists meetings_delete on public.meetings;
create policy meetings_delete on public.meetings for delete to authenticated
  using (user_id = (select auth.uid())
         or (workspace_id is not null and public.is_workspace_admin(workspace_id)));

-- Child tables: readable by anyone who can view the meeting; written by the owner.
do $$
declare t text;
begin
  foreach t in array array['transcript_segments', 'analyses', 'decisions', 'action_items'] loop
    execute format('drop policy if exists %I on public.%I', replace(t, 'transcript_', '') || '_owner', t);
    execute format('drop policy if exists %I on public.%I', t || '_owner', t);
    execute format('drop policy if exists %I on public.%I', t || '_read', t);
    execute format('drop policy if exists %I on public.%I', t || '_owner_write', t);
    execute format(
      'create policy %I on public.%I for select to authenticated using (public.can_view_meeting(meeting_id))',
      t || '_read', t);
    execute format(
      'create policy %I on public.%I for all to authenticated '
      'using (public.owns_meeting(meeting_id)) with check (public.owns_meeting(meeting_id))',
      t || '_owner_write', t);
  end loop;
end $$;

-- TEAM-04: the member a task is linked to may update it (the API allows only the status).
drop policy if exists action_items_assignee_update on public.action_items;
create policy action_items_assignee_update on public.action_items for update to authenticated
  using (owner_user_id = (select auth.uid()) and public.can_view_meeting(meeting_id))
  with check (owner_user_id = (select auth.uid()));

-- ---------- Grants ----------
grant select, insert, update, delete on
  public.workspaces, public.workspace_members, public.workspace_invites
  to meetwise_api, meetwise_app;

do $$
declare t text;
begin
  foreach t in array array['workspaces', 'workspace_members', 'workspace_invites'] loop
    execute format('drop policy if exists %I on public.%I', t || '_service', t);
    execute format(
      'create policy %I on public.%I for all to meetwise_app using (true) with check (true)',
      t || '_service', t);
  end loop;
end $$;
