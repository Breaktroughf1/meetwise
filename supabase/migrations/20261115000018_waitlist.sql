-- ENG-05 (M8): pricing waitlist / pre-order interest (no payment). One row per signed-in user;
-- the plan they would buy and an optional note. Tests hypothesis H4 (MRD section 7).
create table if not exists public.waitlist (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  plan text not null check (plan in ('student', 'pro', 'team')),
  billing text not null default 'monthly' check (billing in ('monthly', 'yearly')),
  note text check (note is null or char_length(note) <= 500),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.waitlist enable row level security;

drop policy if exists waitlist_self on public.waitlist;
create policy waitlist_self on public.waitlist for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

drop policy if exists waitlist_service on public.waitlist;
create policy waitlist_service on public.waitlist for all to meetwise_app using (true) with check (true);

grant select, insert, update, delete on public.waitlist to meetwise_api, meetwise_app;

-- ENG-03: a content-free event for joining the waitlist.
alter table public.analytics_events drop constraint if exists analytics_events_event_check;
alter table public.analytics_events add constraint analytics_events_event_check check (event in (
  'signed_up', 'meeting_created', 'processing_completed', 'processing_failed', 'notes_viewed',
  'item_confirmed', 'item_edited', 'item_deleted', 'export', 'share_link_created', 'feedback',
  'waitlist_joined'));
