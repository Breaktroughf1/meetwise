-- M6: EXP-04 read-only share links, ENG-02 in-app feedback, ENG-03 privacy-friendly analytics.

-- EXP-04: only a SHA-256 of the link token is stored; expiry 1, 7 or 30 days; revocable.
create table if not exists public.share_links (
  id uuid primary key default gen_random_uuid(),
  meeting_id uuid not null references public.meetings (id) on delete cascade,
  token_hash text not null unique check (token_hash ~ '^[0-9a-f]{64}$'),
  created_by uuid references public.profiles (id) on delete set null,
  expires_at timestamptz not null,
  revoked_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists share_links_meeting on public.share_links (meeting_id);

-- ENG-02: one rating (+ optional comment) per user per meeting.
create table if not exists public.feedback (
  id uuid primary key default gen_random_uuid(),
  meeting_id uuid not null references public.meetings (id) on delete cascade,
  user_id uuid not null references public.profiles (id) on delete cascade,
  rating smallint not null check (rating in (-1, 1)),
  comment text check (comment is null or char_length(comment) <= 1000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (meeting_id, user_id)
);

-- ENG-03: events without content. user_hash is a salted SHA-256 (no user id); props are
-- whitelisted per event in the API (services/analytics.py). No client access at all.
create table if not exists public.analytics_events (
  id bigserial primary key,
  event text not null check (event in (
    'signed_up', 'meeting_created', 'processing_completed', 'processing_failed', 'notes_viewed',
    'item_confirmed', 'item_edited', 'item_deleted', 'export', 'share_link_created', 'feedback')),
  user_hash text check (user_hash is null or user_hash ~ '^[0-9a-f]{64}$'),
  props jsonb not null default '{}'::jsonb check (pg_column_size(props) <= 2048),
  created_at timestamptz not null default now()
);
create index if not exists analytics_events_created on public.analytics_events (created_at);

alter table public.share_links enable row level security;
alter table public.feedback enable row level security;
alter table public.analytics_events enable row level security;

drop policy if exists share_links_owner on public.share_links;
create policy share_links_owner on public.share_links for all to authenticated
  using (public.owns_meeting(meeting_id))
  with check (public.owns_meeting(meeting_id) and created_by = (select auth.uid()));

drop policy if exists feedback_self on public.feedback;
create policy feedback_self on public.feedback for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()) and public.can_view_meeting(meeting_id));

grant select, insert, update, delete on public.share_links, public.feedback to meetwise_api;
grant select, insert, update, delete on public.share_links, public.feedback, public.analytics_events
  to meetwise_app;
grant usage, select on sequence public.analytics_events_id_seq to meetwise_app;

do $$
declare t text;
begin
  foreach t in array array['share_links', 'feedback', 'analytics_events'] loop
    execute format('drop policy if exists %I on public.%I', t || '_service', t);
    execute format(
      'create policy %I on public.%I for all to meetwise_app using (true) with check (true)',
      t || '_service', t);
  end loop;
end $$;
