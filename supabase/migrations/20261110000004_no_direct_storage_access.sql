-- Security audit v2 (SA2-01): browsers never touch storage directly. All uploads go through the
-- API, which validates type, signature and size (BR-01/02) and writes with the service role.
-- The owner-folder policies let a signed-in user upload arbitrary files (any type, up to the
-- bucket limit) into their folder via the Storage API, bypassing that validation, and those
-- objects were never cleaned up. Remove them: only the service role can read or write objects.
drop policy if exists "meeting_audio_owner_select" on storage.objects;
drop policy if exists "meeting_audio_owner_insert" on storage.objects;
drop policy if exists "meeting_audio_owner_delete" on storage.objects;
