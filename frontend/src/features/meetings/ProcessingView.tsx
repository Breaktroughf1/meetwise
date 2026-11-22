import { useEffect, useState } from 'react'
import { Alert, Button } from '../../components/ui'
import { mmss } from '../../lib/dates'
import type { MeetingStatus, SourceType } from '../../lib/types'

const STEPS = [
  { key: 'uploaded', label: 'Uploaded' },
  { key: 'transcribing', label: 'Transcribing' },
  { key: 'analyzing', label: 'Analysing' },
  { key: 'completed', label: 'Done' },
] as const

function useElapsed(since: string): string {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(t)
  }, [])
  return mmss(Math.max(0, now - new Date(since).getTime()))
}

export function ProcessingView({
  status,
  sourceType,
  createdAt,
  onRetry,
  retrying,
}: {
  status: MeetingStatus
  sourceType: SourceType
  createdAt: string
  onRetry: () => void
  retrying: boolean
}) {
  const elapsed = useElapsed(createdAt)
  const steps = STEPS.filter(
    (s) => sourceType === 'audio' || sourceType === 'video' || s.key !== 'transcribing',
  )
  const current = status.status === 'failed' ? status.stage ?? 'analyzing' : status.status
  const currentIdx = Math.max(
    0,
    steps.findIndex((s) => s.key === current),
  )

  return (
    <section aria-labelledby="proc-title" className="rounded-xl border border-slate-200 bg-white p-5">
      <h2 id="proc-title" className="text-lg font-semibold">
        {status.status === 'failed' ? 'Processing failed' : 'Processing your meeting'}
      </h2>
      <ol className="mt-4 flex flex-col gap-3 sm:flex-row sm:gap-6" aria-label="Processing steps">
        {steps.map((step, i) => {
          const failedHere = status.status === 'failed' && i === currentIdx
          const done = status.status === 'completed' || i < currentIdx
          const active = !done && !failedHere && i === currentIdx
          const icon = failedHere ? '✕' : done ? '✓' : active ? '◔' : '○'
          const state = failedHere ? 'failed' : done ? 'done' : active ? 'in progress' : 'waiting'
          return (
            <li
              key={step.key}
              aria-current={active ? 'step' : undefined}
              className={`flex items-center gap-2 text-sm ${
                failedHere ? 'text-red-700' : done ? 'text-emerald-700' : active ? 'font-semibold text-indigo-700' : 'text-slate-500'
              }`}
            >
              <span aria-hidden="true" className={active ? 'animate-pulse' : ''}>
                {icon}
              </span>
              {step.label}
              <span className="sr-only">({state})</span>
            </li>
          )
        })}
      </ol>
      {status.status !== 'failed' ? (
        <p className="mt-4 text-sm text-slate-600" role="status" aria-live="polite">
          Elapsed {elapsed}. This page updates automatically.
        </p>
      ) : (
        <div className="mt-4 space-y-3">
          <Alert kind="error">{status.error_message ?? 'Something went wrong.'}</Alert>
          {status.attempts < 3 && (
            <Button onClick={onRetry} disabled={retrying}>
              {retrying ? 'Retrying…' : 'Retry'}
            </Button>
          )}
        </div>
      )}
    </section>
  )
}
