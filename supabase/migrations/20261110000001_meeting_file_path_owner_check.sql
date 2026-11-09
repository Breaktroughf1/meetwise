-- Security audit 2026-11-09 (finding SA-01): a user can update their own meeting rows directly
-- through Supabase's REST API (RLS allows owner writes). Without this constraint they could point
-- file_path at another user's storage object, and the service-role worker would then read
-- (transcribe) or delete it. Storage paths must stay {user_id}/{meeting_id}/... (BR-03).
alter table public.meetings
  add constraint meetings_file_path_owner_prefix
  check (file_path is null or starts_with(file_path, user_id::text || '/' || id::text || '/'));
