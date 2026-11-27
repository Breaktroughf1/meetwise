-- Migration 20261126000021: User-managed meeting templates (full CRUD + filtering)

create table if not exists public.meeting_templates (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  slug text not null check (char_length(slug) between 2 and 64 and slug ~ '^[a-z0-9][a-z0-9_-]*$'),
  name text not null check (char_length(trim(name)) between 1 and 80),
  description text not null default '' check (char_length(description) <= 240),
  instructions text not null check (char_length(trim(instructions)) between 10 and 4000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, slug)
);

create index if not exists idx_meeting_templates_user on public.meeting_templates (user_id);
create index if not exists idx_meetings_template on public.meetings (template);

alter table public.meeting_templates enable row level security;

revoke all on table public.meeting_templates from anon, authenticated;

drop policy if exists meeting_templates_self on public.meeting_templates;
create policy meeting_templates_self on public.meeting_templates for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists meeting_templates_service on public.meeting_templates;
create policy meeting_templates_service on public.meeting_templates for all to meetwise_app
  using (true)
  with check (true);

grant select, insert, update, delete on table public.meeting_templates to meetwise_api, meetwise_app;
