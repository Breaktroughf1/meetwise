-- REV-02: sections of the current analysis the user edited (shown as "Edited"; kept when the
-- analysis is regenerated, AI-11). Values: overview, key_points, open_questions.
alter table public.analyses
  add column if not exists edited_sections text[] not null default '{}'
  check (edited_sections <@ array['overview', 'key_points', 'open_questions']::text[]);
