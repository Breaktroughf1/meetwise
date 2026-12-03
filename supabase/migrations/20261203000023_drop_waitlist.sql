-- MeetWise offers no paid plans: the pricing page and its waitlist (ENG-05, migration 018) are
-- removed. MeetWise has not been deployed publicly, so the table holds only local test data.
drop table if exists public.waitlist;

-- The waitlist event is no longer recorded; drop it from the allowed analytics events.
delete from public.analytics_events where event = 'waitlist_joined';
alter table public.analytics_events drop constraint if exists analytics_events_event_check;
alter table public.analytics_events add constraint analytics_events_event_check check (event in (
  'signed_up', 'meeting_created', 'processing_completed', 'processing_failed', 'notes_viewed',
  'item_confirmed', 'item_edited', 'item_deleted', 'export', 'share_link_created', 'feedback'));
