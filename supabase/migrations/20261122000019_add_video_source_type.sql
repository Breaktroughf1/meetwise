-- Add 'video' to the source_type enum for video meeting uploads.
alter type public.source_type add value if not exists 'video';
