import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { Spinner } from '../components/Spinner'
import { Alert, Button, Checkbox } from '../components/ui'
import { MeetingsList } from '../features/meetings/MeetingsList'
import { listMeetings } from '../lib/api'
import { useDebounced } from '../lib/useDebounced'

/** S-07 Meetings: title or full-text search (300 ms debounce) and date range (HIS-02/03, T-18). */
export function MeetingsPage() {
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState(params.get('q') ?? '')
  const from = params.get('from') ?? ''
  const to = params.get('to') ?? ''
  const inside = params.get('content') === 'true'
  const debouncedQ = useDebounced(q.trim())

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

  const setDate = (key: 'from' | 'to', value: string) =>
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
    content: inside && debouncedQ ? 'true' : undefined,
  }
  const filtered = Boolean(filters.q || filters.from || filters.to)
  const { data, isLoading, error, isFetching } = useQuery({
    queryKey: ['meetings', filters],
    queryFn: () => listMeetings(filters),
    placeholderData: keepPreviousData,
  })

  return (
    <section aria-labelledby="meetings-title" className="space-y-4">
      <h1 id="meetings-title" className="text-title font-semibold">
        Meetings
      </h1>
      <form role="search" onSubmit={(e) => e.preventDefault()} className="flex flex-wrap items-end gap-3">
        <div className="min-w-48 flex-1">
          <label htmlFor="meeting-search" className="block text-small font-medium">
            {inside ? 'Search inside meetings' : 'Search by title'}
          </label>
          <input
            id="meeting-search"
            type="search"
            value={q}
            maxLength={100}
            onChange={(e) => setQ(e.target.value)}
            className="mt-1 block w-full rounded-md border border-border-strong bg-surface px-3 py-2 text-small"
          />
        </div>
        <div>
          <label htmlFor="date-from" className="block text-small font-medium">
            From
          </label>
          <input id="date-from" type="date" value={from} max={to || undefined} onChange={(e) => setDate('from', e.target.value)} className="mt-1 rounded-md border border-border-strong bg-surface px-3 py-2 text-small" />
        </div>
        <div>
          <label htmlFor="date-to" className="block text-small font-medium">
            To
          </label>
          <input id="date-to" type="date" value={to} min={from || undefined} onChange={(e) => setDate('to', e.target.value)} className="mt-1 rounded-md border border-border-strong bg-surface px-3 py-2 text-small" />
        </div>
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
            onClick={() => {
              setQ('')
              setParams({}, { replace: true })
            }}
          >
            Clear filters
          </Button>
        )}
      </form>
      {isLoading && <Spinner label="Loading meetings" />}
      {error && <Alert kind="error">{(error as Error).message}</Alert>}
      {data && (
        <p className="text-small text-muted" role="status" aria-live="polite" aria-busy={isFetching}>
          {data.items.length} {data.items.length === 1 ? 'meeting' : 'meetings'}
        </p>
      )}
      {data &&
        (data.items.length === 0 ? (
          filtered ? (
            <p className="text-muted">No meetings match these filters.</p>
          ) : (
            <p className="text-muted">
              No meetings yet.{' '}
              <Link to="/meetings/new" className="text-accent underline">
                Upload your first meeting
              </Link>
            </p>
          )
        ) : (
          <MeetingsList meetings={data.items} />
        ))}
    </section>
  )
}
