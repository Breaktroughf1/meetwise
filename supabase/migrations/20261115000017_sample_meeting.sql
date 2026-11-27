-- ENG-04 (M8): a sample meeting new users can explore. It is an ordinary meeting the user owns
-- (same RLS), marked so that it never triggers reminders and can be labelled "Sample".
alter table public.meetings add column if not exists is_sample boolean not null default false;
create unique index if not exists meetings_one_sample_per_user on public.meetings (user_id)
  where is_sample;

-- ENG-01 digest: tasks in sample meetings never trigger a reminder.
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
          and not m.is_sample
          and a.status <> 'completed' and a.due_date is not null and a.due_date <= p_today)
$$;

revoke all on function public.reminder_recipients(date) from public, anon, authenticated;
grant execute on function public.reminder_recipients(date) to meetwise_app;
