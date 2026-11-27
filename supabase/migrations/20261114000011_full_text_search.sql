-- HIS-03: full-text search over transcripts and notes (English stemming; names still match as
-- plain tokens). Expression indexes match the queries in backend/app/api/meetings.py; RLS still
-- applies to every search because the API runs it in the user's session.
create index if not exists transcript_segments_fts
  on public.transcript_segments using gin (to_tsvector('english', text));
create index if not exists decisions_fts
  on public.decisions using gin (to_tsvector('english', decision_text));
create index if not exists action_items_fts
  on public.action_items using gin (to_tsvector('english', task_text));
