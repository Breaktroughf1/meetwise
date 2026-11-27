-- ENG-01 (M7): daily email digest of tasks due today or overdue, with an opt-out.
alter table public.profiles add column if not exists reminders_enabled boolean not null default true;
alter table public.profiles add column if not exists last_reminder_on date;

-- Who gets today's digest: reminders on, not sent yet today, a confirmed email address, and at
-- least one open task due today or earlier (in their own meetings, or linked to them, TEAM-04).
-- Security definer because the app roles cannot read auth.users (emails).
create or replace function public.reminder_recipients(p_today date)
returns table (user_id uuid, email text)
language sql stable security definer set search_path = public as $$
  select p.id, u.email::text
    from public.profiles p
    join auth.users u on u.id = p.id
   where p.reminders_enabled
     and p.last_reminder_on is distinct from p_today
     and u.email is not null and u.email_confirmed_at is not null
     and exists (
       select 1 from public.action_items a
         join public.meetings m on m.id = a.meeting_id
        where (m.user_id = p.id or a.owner_user_id = p.id)
          and a.status <> 'completed' and a.due_date is not null and a.due_date <= p_today)
$$;

revoke all on function public.reminder_recipients(date) from public, anon, authenticated;
grant execute on function public.reminder_recipients(date) to meetwise_app;
