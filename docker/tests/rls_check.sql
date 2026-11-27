-- RLS verification for the local stack (D-02). Everything runs in one transaction and is rolled back.
-- Usage: docker/scripts/verify.sh
\set ON_ERROR_STOP on
\set QUIET on
\pset tuples_only on
begin;

-- Two users; the signup trigger must create their profiles.
insert into auth.users (id, instance_id, aud, role, email, raw_user_meta_data, created_at, updated_at)
values
  ('00000000-0000-0000-0000-00000000000a', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
   'a@example.test', '{"adult_confirmed": true, "privacy_notice_version": "v0.1"}', now(), now()),
  ('00000000-0000-0000-0000-00000000000b', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',
   'b@example.test', '{"adult_confirmed": true, "privacy_notice_version": "v0.1"}', now(), now());

do $$ begin
  if (select count(*) from public.profiles) < 2 then raise exception 'FAIL: signup trigger did not create profiles'; end if;
end $$;

-- TC-01 (DB side): signup without the 18+ flag is rejected by the trigger.
do $$ begin
  begin
    insert into auth.users (id, instance_id, aud, role, email, raw_user_meta_data, created_at, updated_at)
    values ('00000000-0000-0000-0000-00000000000c', '00000000-0000-0000-0000-000000000000', 'authenticated',
            'authenticated', 'c@example.test', '{}', now(), now());
    raise exception 'FAIL: user without 18+ confirmation was created';
  exception when raise_exception then
    if sqlerrm like 'FAIL:%' then raise; end if;
  end;
end $$;

insert into public.meetings (id, user_id, title, meeting_date, source_type, consent_confirmed_at, status)
values ('10000000-0000-0000-0000-00000000000a', '00000000-0000-0000-0000-00000000000a', 'A meeting',
        current_date, 'pasted_text', now(), 'uploaded');
insert into public.action_items (meeting_id, task_text) values ('10000000-0000-0000-0000-00000000000a', 'A task');
insert into public.jobs (meeting_id, type) values ('10000000-0000-0000-0000-00000000000a', 'analyze');
insert into storage.objects (bucket_id, name, owner)
values ('meeting-audio', '00000000-0000-0000-0000-00000000000a/10000000-0000-0000-0000-00000000000a/x.mp3',
        '00000000-0000-0000-0000-00000000000a');

-- Bucket must be private.
do $$ begin
  if (select public from storage.buckets where id = 'meeting-audio') is distinct from false then
    raise exception 'FAIL: meeting-audio bucket missing or public';
  end if;
end $$;

-- Every public table has RLS enabled.
do $$ declare t text; begin
  for t in select relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
           where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity loop
    raise exception 'FAIL: table public.% has RLS disabled', t;
  end loop;
end $$;

-- R-3: browser roles (Supabase REST API) have no direct table access at all.
set local role authenticated;
select set_config('request.jwt.claims', '{"sub":"00000000-0000-0000-0000-00000000000a","role":"authenticated"}', true);
do $$ begin
  begin
    perform 1 from public.meetings;
    raise exception 'FAIL: authenticated can read tables directly';
  exception when insufficient_privilege then null;
  end;
end $$;
do $$ begin
  begin
    perform public.take_rate_limit('x', 1, 1);
    raise exception 'FAIL: authenticated can call take_rate_limit';
  exception when insufficient_privilege then null;
  end;
end $$;
reset role;
set local role anon;
do $$ begin
  begin
    perform 1 from public.meetings;
    raise exception 'FAIL: anon can read tables directly';
  exception when insufficient_privilege then null;
  end;
end $$;
reset role;

-- As user B through the API role (TC-03): sees nothing of A's.
set local role meetwise_api;
select set_config('request.jwt.claims', '{"sub":"00000000-0000-0000-0000-00000000000b","role":"authenticated"}', true);
do $$ begin
  if (select count(*) from public.meetings) <> 0 then raise exception 'FAIL: B can see A''s meetings'; end if;
  if (select count(*) from public.action_items) <> 0 then raise exception 'FAIL: B can see A''s action items'; end if;
  if (select count(*) from public.profiles) <> 1 then raise exception 'FAIL: B sees other profiles'; end if;
  if (select count(*) from storage.objects) <> 0 then raise exception 'FAIL: B can see storage objects'; end if;
end $$;
-- Job internals are not readable by the API role (it may only check meeting_id/state of its
-- own meetings' jobs to enqueue idempotently), and B sees none of A's jobs.
do $$ begin
  begin
    perform last_error from public.jobs;
    raise exception 'FAIL: job internals readable by the API role';
  exception when insufficient_privilege then null;
  end;
  if (select count(*) from (select meeting_id from public.jobs) j) <> 0 then
    raise exception 'FAIL: B can see A''s jobs';
  end if;
  begin
    perform 1 from public.deletion_log;
    raise exception 'FAIL: deletion_log readable by the API role';
  exception when insufficient_privilege then null;
  end;
end $$;
-- B cannot write a row owned by A.
do $$ begin
  begin
    insert into public.meetings (user_id, title, meeting_date, source_type, consent_confirmed_at)
    values ('00000000-0000-0000-0000-00000000000a', 'spoof', current_date, 'pasted_text', now());
    raise exception 'FAIL: B inserted a meeting for A';
  exception when insufficient_privilege then null;
  end;
  update public.action_items set task_text = 'hacked';
end $$;
-- SA-01: B cannot point one of their own meetings at someone else's storage object.
do $$ begin
  insert into public.meetings (id, user_id, title, meeting_date, source_type, consent_confirmed_at)
  values ('10000000-0000-0000-0000-00000000000b', '00000000-0000-0000-0000-00000000000b', 'B',
          current_date, 'audio', now());
  begin
    update public.meetings set file_path =
      '00000000-0000-0000-0000-00000000000a/10000000-0000-0000-0000-00000000000a/x.mp3'
    where id = '10000000-0000-0000-0000-00000000000b';
    raise exception 'FAIL: B pointed file_path at A''s object';
  exception when check_violation then null;
  end;
  delete from public.meetings where id = '10000000-0000-0000-0000-00000000000b';
  if exists (select 1 from public.action_items) then raise exception 'FAIL: B update touched rows'; end if;
end $$;

-- As user A: sees their own rows.
select set_config('request.jwt.claims', '{"sub":"00000000-0000-0000-0000-00000000000a","role":"authenticated"}', true);
do $$ begin
  if (select count(*) from public.meetings) <> 1 then raise exception 'FAIL: A cannot see own meeting'; end if;
  if (select count(*) from public.action_items) <> 1 then raise exception 'FAIL: A cannot see own task'; end if;
  if (select count(*) from storage.objects) <> 0 then raise exception 'FAIL: storage readable without the service role'; end if;
end $$;

-- TEAM-02 (DB side): workspace membership. As the migration owner: workspace W with A as admin,
-- A's meeting moved into it.
reset role;
insert into public.workspaces (id, name, created_by)
values ('20000000-0000-0000-0000-000000000001', 'W', '00000000-0000-0000-0000-00000000000a');
insert into public.workspace_members (workspace_id, user_id, role)
values ('20000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-00000000000a', 'admin');
update public.meetings set workspace_id = '20000000-0000-0000-0000-000000000001'
 where id = '10000000-0000-0000-0000-00000000000a';
set local role meetwise_api;
select set_config('request.jwt.claims', '{"sub":"00000000-0000-0000-0000-00000000000b","role":"authenticated"}', true);
do $$ begin
  if (select count(*) from public.meetings) <> 0 then raise exception 'FAIL: non-member sees a workspace meeting'; end if;
  if (select count(*) from public.workspaces) <> 0 then raise exception 'FAIL: non-member sees the workspace'; end if;
  begin
    insert into public.workspace_members (workspace_id, user_id, role)
    values ('20000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-00000000000b', 'admin');
    raise exception 'FAIL: B joined a workspace without an invite';
  exception when insufficient_privilege then null;
  end;
end $$;
reset role;
insert into public.workspace_members (workspace_id, user_id, role)
values ('20000000-0000-0000-0000-000000000001', '00000000-0000-0000-0000-00000000000b', 'member');
set local role meetwise_api;
select set_config('request.jwt.claims', '{"sub":"00000000-0000-0000-0000-00000000000b","role":"authenticated"}', true);
do $$ begin
  if (select count(*) from public.meetings) <> 1 then raise exception 'FAIL: member cannot see the workspace meeting'; end if;
  if (select count(*) from public.action_items) <> 1 then raise exception 'FAIL: member cannot see its tasks'; end if;
  update public.action_items set task_text = 'hacked';
  if exists (select 1 from public.action_items where task_text = 'hacked') then
    raise exception 'FAIL: member edited the owner''s task';
  end if;
  delete from public.meetings;
  if (select count(*) from public.meetings) <> 1 then raise exception 'FAIL: member deleted the owner''s meeting'; end if;
  update public.workspace_members set role = 'admin';
  if exists (select 1 from public.workspace_members where role = 'admin'
              and user_id = '00000000-0000-0000-0000-00000000000b') then
    raise exception 'FAIL: member promoted themselves';
  end if;
end $$;

reset role;
rollback;
\echo 'RLS checks passed'
