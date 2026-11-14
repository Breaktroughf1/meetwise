-- SRCH-01 / SRCH-02 (M6): embeddings of transcript segments for semantic search and questions
-- across meetings. Uses pgvector when the database has it (Supabase cloud; the local db image).
-- Without it the table is not created and the API reports semantic search as unavailable.
do $mig$
declare
  ext_schema text;
begin
  if not exists (select 1 from pg_available_extensions where name = 'vector') then
    raise notice 'pgvector not available: semantic search disabled';
    return;
  end if;
  if exists (select 1 from pg_namespace where nspname = 'extensions') then
    create extension if not exists vector with schema extensions;  -- Supabase convention
  else
    create extension if not exists vector;
  end if;
  select n.nspname into ext_schema
    from pg_extension e join pg_namespace n on n.oid = e.extnamespace where e.extname = 'vector';
  -- The app roles need to see the vector type and operators wherever the extension lives.
  execute format('grant usage on schema %I to meetwise_app, meetwise_api', ext_schema);

  execute format($tbl$
    create table if not exists public.segment_embeddings (
      meeting_id uuid not null references public.meetings (id) on delete cascade,
      segment_idx int not null,
      embedding %1$I.vector(768) not null,
      model text not null,
      created_at timestamptz not null default now(),
      primary key (meeting_id, segment_idx)
    )$tbl$, ext_schema);
  execute format(
    'create index if not exists segment_embeddings_hnsw on public.segment_embeddings '
    'using hnsw (embedding %1$I.vector_cosine_ops)', ext_schema);

  alter table public.segment_embeddings enable row level security;
  drop policy if exists segment_embeddings_read on public.segment_embeddings;
  create policy segment_embeddings_read on public.segment_embeddings for select to authenticated
    using (public.can_view_meeting(meeting_id));
  drop policy if exists segment_embeddings_service on public.segment_embeddings;
  create policy segment_embeddings_service on public.segment_embeddings for all to meetwise_app
    using (true) with check (true);
  grant select on public.segment_embeddings to meetwise_api;
  grant select, insert, update, delete on public.segment_embeddings to meetwise_app;

  -- Nearest segments to a query vector among the meetings the caller can see (security invoker:
  -- RLS applies). The query vector arrives as text '[v1,...,v768]'.
  execute format($fn$
    create or replace function public.semantic_segments(p_query text, p_limit int)
    returns table (meeting_id uuid, segment_idx int, distance double precision)
    language sql stable security invoker set search_path = public, %1$I as $body$
      select e.meeting_id, e.segment_idx, (e.embedding <=> p_query::vector) as distance
        from public.segment_embeddings e
        join public.meetings m on m.id = e.meeting_id and m.status <> 'draft'
       order by e.embedding <=> p_query::vector
       limit least(greatest(p_limit, 1), 50)
    $body$ $fn$, ext_schema);
  revoke all on function public.semantic_segments(text, int) from public, anon, authenticated;
  grant execute on function public.semantic_segments(text, int) to meetwise_api;
end $mig$;
