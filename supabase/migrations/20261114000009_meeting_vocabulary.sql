-- STT-05: optional names and terms per meeting, sent with the participant names to the
-- transcription provider as vocabulary hints (FSD S-04). At most 50 entries (PRD STT-05).
-- Covered by the existing table grants and RLS policies on public.meetings.
alter table public.meetings
  add column if not exists vocabulary text[] not null default '{}'
  check (cardinality(vocabulary) <= 50);
