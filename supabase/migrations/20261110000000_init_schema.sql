-- MeetWise R0 core schema (docs/08-technical-design.md §3)
-- Applies to Supabase Postgres. RLS is enabled on every table (CLAUDE.md rule 1).

-- ---------- types ----------
create type meeting_status as enum ('draft','uploaded','transcribing','analyzing','completed','failed');
create type source_type    as enum ('audio','transcript_file','pasted_text');
create type task_status    as enum ('pending','in_progress','completed');
create type confidence     as enum ('high','medium','low');

-- ---------- helpers ----------
create or replace function public.set_updated_at() returns trigger
language plpgsql as $$
begin
  new.updated_at := now();
  return new;
end $$;

-- ---------- profiles ----------
create table public.profiles (
  id uuid primary key references auth.users on delete cascade,
  display_name text,
  is_adult_confirmed_at timestamptz not null,
  privacy_notice_version text not null,
  audio_retention_days int not null default 30 check (audio_retention_days in (7, 30, -1)),
  created_at timestamptz not null default now()
);

-- Create a profile when a user signs up. The frontend passes
-- options.data = { adult_confirmed: true, privacy_notice_version: 'v0.1', display_name }.
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if coalesce((new.raw_user_meta_data ->> 'adult_confirmed')::boolean, false) is not true then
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

create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- ---------- meetings ----------
create table public.meetings (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles(id) on delete cascade,
  workspace_id uuid null,                                   -- R2 (team workspaces)
  title text not null check (char_length(title) between 1 and 120),
  meeting_date date not null,
  participants text[] not null default '{}',
  source_type source_type not null,
  file_path text,
  original_filename text,
  file_size_bytes int,
  duration_seconds int,
  status meeting_status not null default 'draft',
  error_stage text,
  error_code text,
  attempts int not null default 0,
  consent_confirmed_at timestamptz not null,
  speaker_names jsonb not null default '{}'::jsonb,         -- {"A": "Ravi"}
  stt_job_id text,
  processed_at timestamptz,
  audio_deleted_at timestamptz,
  search_tsv tsvector,                                      -- R1 full-text search
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index meetings_user_date_idx on public.meetings (user_id, meeting_date desc);
create trigger meetings_updated_at before update on public.meetings
  for each row execute function public.set_updated_at();

-- ---------- transcript segments ----------
create table public.transcript_segments (
  id bigserial primary key,
  meeting_id uuid not null references public.meetings(id) on delete cascade,
  idx int not null,
  start_ms int,
  end_ms int,
  speaker text,
  text text not null,
  original_text text not null,                              -- kept for comparison (REV-05)
  unique (meeting_id, idx)
);

-- ---------- analyses ----------
create table public.analyses (
  id uuid primary key default gen_random_uuid(),
  meeting_id uuid not null references public.meetings(id) on delete cascade,
  overview text not null,
  key_points jsonb not null default '[]'::jsonb,
  open_questions jsonb not null default '[]'::jsonb,
  provider text not null,
  model text not null,
  prompt_version text not null,
  input_tokens int,
  output_tokens int,
  cost_usd numeric(10,5),
  is_current boolean not null default true,
  created_at timestamptz not null default now()
);
create index analyses_meeting_idx on public.analyses (meeting_id) where is_current;

-- ---------- decisions ----------
create table public.decisions (
  id uuid primary key default gen_random_uuid(),
  meeting_id uuid not null references public.meetings(id) on delete cascade,
  decision_text text not null,
  evidence text,
  segment_idx int,
  needs_review boolean not null default false,
  confirmed boolean not null default false,
  edited_by_user boolean not null default false,
  source text not null default 'ai' check (source in ('ai','user')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index decisions_meeting_idx on public.decisions (meeting_id);
create trigger decisions_updated_at before update on public.decisions
  for each row execute function public.set_updated_at();

-- ---------- action items ----------
create table public.action_items (
  id uuid primary key default gen_random_uuid(),
  meeting_id uuid not null references public.meetings(id) on delete cascade,
  task_text text not null check (char_length(task_text) <= 300),
  owner text,
  owner_member_id uuid null,                                -- R2
  due_date date,
  due_date_text text,
  status task_status not null default 'pending',
  evidence text,
  segment_idx int,
  confidence confidence not null default 'medium',
  needs_review boolean not null default false,
  confirmed boolean not null default false,
  edited_by_user boolean not null default false,
  source text not null default 'ai' check (source in ('ai','user')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index action_items_meeting_idx on public.action_items (meeting_id);
create trigger action_items_updated_at before update on public.action_items
  for each row execute function public.set_updated_at();

-- ---------- jobs (ADR-006; used after the demo, DD-01) ----------
create table public.jobs (
  id bigserial primary key,
  meeting_id uuid not null references public.meetings(id) on delete cascade,
  type text not null check (type in ('transcribe','analyze','retention','reminder')),
  state text not null default 'queued' check (state in ('queued','running','done','failed')),
  attempts int not null default 0,
  run_after timestamptz not null default now(),
  locked_at timestamptz,
  last_error text,
  stt_job_id text,
  stt_minutes numeric(8,2),
  created_at timestamptz not null default now()
);
create index jobs_queue_idx on public.jobs (state, run_after);

-- ---------- deletion log (audit only, no content) ----------
create table public.deletion_log (
  id bigserial primary key,
  user_id uuid,
  meeting_id uuid,
  reason text,
  deleted_at timestamptz not null default now()
);

-- ---------- Row Level Security ----------
alter table public.profiles            enable row level security;
alter table public.meetings            enable row level security;
alter table public.transcript_segments enable row level security;
alter table public.analyses            enable row level security;
alter table public.decisions           enable row level security;
alter table public.action_items        enable row level security;
alter table public.jobs                enable row level security;   -- no policies: no client access
alter table public.deletion_log        enable row level security;   -- no policies: no client access

create policy profiles_self on public.profiles for all to authenticated
  using (id = (select auth.uid())) with check (id = (select auth.uid()));

create policy meetings_owner on public.meetings for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

create policy segments_owner on public.transcript_segments for all to authenticated
  using (exists (select 1 from public.meetings m where m.id = meeting_id and m.user_id = (select auth.uid())))
  with check (exists (select 1 from public.meetings m where m.id = meeting_id and m.user_id = (select auth.uid())));

create policy analyses_owner on public.analyses for all to authenticated
  using (exists (select 1 from public.meetings m where m.id = meeting_id and m.user_id = (select auth.uid())))
  with check (exists (select 1 from public.meetings m where m.id = meeting_id and m.user_id = (select auth.uid())));

create policy decisions_owner on public.decisions for all to authenticated
  using (exists (select 1 from public.meetings m where m.id = meeting_id and m.user_id = (select auth.uid())))
  with check (exists (select 1 from public.meetings m where m.id = meeting_id and m.user_id = (select auth.uid())));

create policy action_items_owner on public.action_items for all to authenticated
  using (exists (select 1 from public.meetings m where m.id = meeting_id and m.user_id = (select auth.uid())))
  with check (exists (select 1 from public.meetings m where m.id = meeting_id and m.user_id = (select auth.uid())));

-- ---------- Storage: private bucket, owner-only paths ({user_id}/{meeting_id}/{uuid}.{ext}) ----------
insert into storage.buckets (id, name, public, file_size_limit)
values ('meeting-audio', 'meeting-audio', false, 52428800)
on conflict (id) do nothing;

create policy "meeting_audio_owner_select" on storage.objects for select to authenticated
  using (bucket_id = 'meeting-audio' and (storage.foldername(name))[1] = (select auth.uid())::text);

create policy "meeting_audio_owner_insert" on storage.objects for insert to authenticated
  with check (bucket_id = 'meeting-audio' and (storage.foldername(name))[1] = (select auth.uid())::text);

create policy "meeting_audio_owner_delete" on storage.objects for delete to authenticated
  using (bucket_id = 'meeting-audio' and (storage.foldername(name))[1] = (select auth.uid())::text);
