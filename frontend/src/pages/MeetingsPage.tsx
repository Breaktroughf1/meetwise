import { FileText, Plus, Search, X } from 'lucide-react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Alert, Button, buttonClasses, Checkbox, EmptyState, Icon, LoadingRegion, Page, PageHeader, SelectField, Skeleton, TextField } from '../components/ui'
import { MeetingsList } from '../features/meetings/MeetingsList'
import { FALLBACK_TEMPLATES } from '../features/templates/templateLabels'
import { listMeetings, listTemplates } from '../lib/api'
import { useDebounced } from '../lib/useDebounced'

/** S-07 Meetings: title or full-text search (300 ms debounce), template and date range (HIS-02/03, T-18). */
export function MeetingsPage() {
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState(params.get('q') ?? '')
  const from = params.get('from') ?? ''
  const to = params.get('to') ?? ''
  const template = params.get('template') ?? ''
  const inside = params.get('content') === 'true'
  const debouncedQ = useDebounced(q.trim())

  const templatesQuery = useQuery({ queryKey: ['templates'], queryFn: listTemplates, staleTime: 60_000 })
  const templates = templatesQuery.data?.items
  const templateOptions = templates?.length
    ? templates.map((t) => ({ slug: t.slug, name: t.is_builtin ? t.name : `${t.name} (Custom)` }))
    : FALLBACK_TEMPLATES.map((t) => ({ slug: t.slug, name: t.name }))

  useEffect(() => {
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        if (debouncedQ) next.set('q', debouncedQ)
        else next.delete('q')
        return next
      },
      { replace: true },
    )
  }, [debouncedQ, setParams])

  const setParam = (key: 'from' | 'to' | 'template', value: string) =>
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        if (value) next.set(key, value)
        else next.delete(key)
        return next
      },
      { replace: true },
    )

  const filters = {
    q: debouncedQ || undefined,
    from: from || undefined,
    to: to || undefined,
    template: template || undefined,
    content: inside && debouncedQ ? 'true' : undefined,
  }
  const filtered = Boolean(filters.q || filters.from || filters.to || filters.template)
  const { data, isLoading, error, isFetching } = useQuery({
    queryKey: ['meetings', filters],
    queryFn: () => listMeetings(filters),
    placeholderData: keepPreviousData,
  })

  return (
    <Page labelledBy="meetings-title">
      <PageHeader id="meetings-title" title="Meetings" />
      <form role="search" onSubmit={(e) => e.preventDefault()} className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_12rem_9.5rem_9.5rem] sm:items-end">
          <TextField
            id="meeting-search"
            type="search"
            label={inside ? 'Search inside meetings' : 'Search by title'}
            value={q}
            maxLength={100}
            onChange={(e) => setQ(e.target.value)}
          />
          <SelectField
            id="meeting-template-filter"
            label="Template"
            value={template}
            onChange={(e) => setParam('template', e.target.value)}
          >
            <option value="">All templates</option>
            {templateOptions.map((t) => (
              <option key={t.slug} value={t.slug}>
                {t.name}
              </option>
            ))}
          </SelectField>
          <TextField id="date-from" type="date" label="From" value={from} max={to || undefined} onChange={(e) => setParam('from', e.target.value)} />
          <TextField id="date-to" type="date" label="To" value={to} min={from || undefined} onChange={(e) => setParam('to', e.target.value)} />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Checkbox
            label="Search inside meetings (transcripts and notes)"
            checked={inside}
            onChange={(e) =>
              setParams(
                (prev) => {
                  const next = new URLSearchParams(prev)
                  if (e.target.checked) next.set('content', 'true')
                  else next.delete('content')
                  return next
                },
                { replace: true },
              )
            }
          />
          {filtered && (
            <Button
              variant="ghost"
              size="sm"
              icon={X}
              onClick={() => {
                setQ('')
                setParams({}, { replace: true })
              }}
            >
              Clear filters
            </Button>
          )}
        </div>
      </form>
      {isLoading && (
        <LoadingRegion label="Loading meetings" className="space-y-px overflow-hidden rounded-lg bg-surface shadow-1">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="p-4">
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="mt-2 h-3 w-1/3" />
            </div>
          ))}
        </LoadingRegion>
      )}
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {data && (
        <p className="text-small text-muted" role="status" aria-live="polite" aria-busy={isFetching}>
          {data.items.length} {data.items.length === 1 ? 'meeting' : 'meetings'}
        </p>
      )}
      {data &&
        (data.items.length === 0 ? (
          filtered ? (
            <EmptyState icon={Search} title="No meetings match these filters.">
              Try other words or dates, or clear the filters.
            </EmptyState>
          ) : (
            <EmptyState
              icon={FileText}
              title="No meetings yet."
              action={
                <Link to="/meetings/new" className={buttonClasses('primary')}>
                  <Icon as={Plus} />
                  Upload your first meeting
                </Link>
              }
            >
              Upload a recording or transcript, paste text, or record in the browser.
            </EmptyState>
          )
        ) : (
          <MeetingsList meetings={data.items} templates={templates} />
        ))}
    </Page>
  )
}
