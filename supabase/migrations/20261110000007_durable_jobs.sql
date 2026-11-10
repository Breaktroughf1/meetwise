-- T-08 / R-2 (ADR-006): durable processing queue on the existing jobs table, replacing FastAPI
-- BackgroundTasks (DD-01). Workers claim jobs with FOR UPDATE SKIP LOCKED and keep a lease
-- (locked_at) alive; expired leases are re-queued, so a restart no longer loses work.

-- At most one queued/running job per meeting: no duplicate processing, idempotent enqueue.
create unique index if not exists jobs_one_active_per_meeting
  on public.jobs (meeting_id) where state in ('queued', 'running');

-- Worker (API login role): full access through a service policy.
grant select, insert, update, delete on public.jobs to meetwise_app;
grant usage, select on sequence public.jobs_id_seq to meetwise_app;
drop policy if exists jobs_service on public.jobs;
create policy jobs_service on public.jobs for all to meetwise_app using (true) with check (true);

-- User requests enqueue in the same transaction as the meeting change (upload, Retry), only for
-- their own meetings. INSERT ... ON CONFLICT needs SELECT on the conflict columns, so the API
-- role may read only meeting_id/state of its own meetings' jobs; other job columns stay hidden.
grant insert on public.jobs to meetwise_api;
grant select (meeting_id, state) on public.jobs to meetwise_api;
drop policy if exists jobs_owner_conflict_check on public.jobs;
create policy jobs_owner_conflict_check on public.jobs for select to authenticated
  using (exists (select 1 from public.meetings m
                 where m.id = meeting_id and m.user_id = (select auth.uid())));
grant usage on sequence public.jobs_id_seq to meetwise_api;
drop policy if exists jobs_owner_enqueue on public.jobs;
create policy jobs_owner_enqueue on public.jobs for insert to authenticated
  with check (
    type in ('transcribe', 'analyze') and state = 'queued'
    and exists (select 1 from public.meetings m
                where m.id = meeting_id and m.user_id = (select auth.uid()))
  );
