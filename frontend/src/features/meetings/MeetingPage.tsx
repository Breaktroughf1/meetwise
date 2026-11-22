import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useParams } from 'react-router'
import { StatusBadge } from '../../components/badges'
import { Spinner } from '../../components/Spinner'
import { Tabs } from '../../components/Tabs'
import { Alert } from '../../components/ui'
import { ApiError, getMeeting, getMeetingStatus, retryMeeting } from '../../lib/api'
import { duration, formatDate } from '../../lib/dates'
import type { MeetingDetail } from '../../lib/types'
import { NotFoundPage } from '../../pages/NotFoundPage'
import { ActionItemsSection, DecisionConfirm } from './ActionItemsSection'
import { MediaPlayer, type MediaPlayerHandle } from './MediaPlayer'
import { MeetingActions } from './MeetingActions'
import { NotesTab } from './NotesTab'
import { FeedbackWidget } from '../sharing/FeedbackWidget'
import { PrintableNotes } from './PrintableNotes'
import { ProcessingView } from './ProcessingView'
import { TranscriptTab, type TranscriptFocus } from './TranscriptTab'

export const AI_BANNER =
  'AI-generated notes may contain errors. Review owners, dates and decisions before sharing.'
const POLL_MS = 3000
const DONE = new Set(['completed', 'failed'])

export function needsAttention(m: MeetingDetail): boolean {
  return (
    m.decisions.some((d) => d.needs_review || !d.confirmed) ||
    m.action_items.some((a) => a.needs_review || !a.confirmed)
  )
}

export type MeetingPageSlots = {
  headerActions?: (m: MeetingDetail) => ReactNode
}

export function MeetingPage({ slots = {} }: { slots?: MeetingPageSlots }) {
  const { id = '' } = useParams()
  const queryClient = useQueryClient()
  const [tab, setTab] = useState('notes')
  const [focus, setFocus] = useState<TranscriptFocus>(null)
  const [currentTimeMs, setCurrentMs] = useState(0)
  const playerRef = useRef<MediaPlayerHandle>(null)

  useEffect(() => {
    if (!focus) return
    const t = setTimeout(() => setFocus(null), 3000) // highlight for 3 s (REV-06)
    return () => clearTimeout(t)
  }, [focus])

  const meeting = useQuery({ queryKey: ['meeting', id], queryFn: () => getMeeting(id) })
  const status = useQuery({
    queryKey: ['meeting-status', id],
    queryFn: () => getMeetingStatus(id),
    enabled: meeting.isSuccess && meeting.data.status !== 'completed',
    refetchInterval: (q) => (q.state.data && DONE.has(q.state.data.status) ? false : POLL_MS),
  })

  const liveStatus = status.data?.status
  useEffect(() => {
    if (liveStatus && liveStatus !== meeting.data?.status && DONE.has(liveStatus)) {
      void queryClient.invalidateQueries({ queryKey: ['meeting', id] })
      void queryClient.invalidateQueries({ queryKey: ['meetings'] })
    }
  }, [liveStatus, meeting.data?.status, id, queryClient])

  const retry = useMutation({
    mutationFn: () => retryMeeting(id),
    onSuccess: (s) => {
      queryClient.setQueryData(['meeting-status', id], s)
      void queryClient.invalidateQueries({ queryKey: ['meeting', id] })
    },
  })

  if (meeting.isLoading) return <Spinner label="Loading meeting" />
  if (meeting.error) {
    if (meeting.error instanceof ApiError && meeting.error.status === 404) return <NotFoundPage />
    return <Alert kind="error">{(meeting.error as Error).message}</Alert>
  }
  const m = meeting.data!
  const current = status.data ?? {
    status: m.status,
    stage: m.error_stage,
    error_code: m.error_code,
    error_message: m.error_message,
    progress: 0,
    attempts: m.attempts,
  }
  const completed = m.status === 'completed'

  function openEvidence(idx: number) {
    // REV-06 demo subset: switch tab, scroll to the segment, highlight it for 3 s.
    setTab('transcript')
    setFocus((prev) => ({ idx, nonce: (prev?.nonce ?? 0) + 1 }))
  }

  function handleSeekMedia(ms: number) {
    playerRef.current?.seekTo(ms, true)
  }

  const hasMedia = m.source_type === 'audio' || m.source_type === 'video'

  return (
    <article aria-labelledby="meeting-title" className="space-y-5">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 id="meeting-title" className="text-2xl font-semibold break-words">
            {m.title}
          </h1>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-600">
            <span>{formatDate(m.meeting_date)}</span>
            <span>Duration {duration(m.duration_seconds)}</span>
            {m.original_filename && <span className="break-all">{m.original_filename}</span>}
            <StatusBadge status={completed ? 'completed' : current.status} />
            {m.template && m.template !== 'general' && (
              <span className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700 capitalize">
                ⚡ {m.template.replace(/_/g, ' ')}
              </span>
            )}
            {m.workspace_name && (
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                <span aria-hidden="true">◇</span>
                {m.workspace_name}
                {!m.is_owner && ' · read only'}
              </span>
            )}
          </p>
        </div>
        {slots.headerActions ? slots.headerActions(m) : <MeetingActions meeting={m} />}
      </header>
      {m.is_sample && (
        <p role="note" className="rounded-md border border-indigo-200 bg-indigo-50 px-3 py-2 text-sm text-indigo-900">
          <span aria-hidden="true">ⓘ </span>
          This is a sample meeting from a made-up script. Explore it, edit it or delete it whenever you like.
        </p>
      )}

      {!completed && (
        <ProcessingView
          status={current}
          sourceType={m.source_type}
          createdAt={m.created_at}
          onRetry={() => retry.mutate()}
          retrying={retry.isPending}
        />
      )}
      {retry.error && <Alert kind="error">{(retry.error as Error).message}</Alert>}

      {completed && (
        <>
          {needsAttention(m) && <Alert kind="info">{AI_BANNER}</Alert>}

          {hasMedia && (
            <MediaPlayer
              ref={playerRef}
              meetingId={m.id}
              sourceType={m.source_type}
              durationSeconds={m.duration_seconds}
              currentTimeMs={currentTimeMs}
              onTimeUpdate={setCurrentMs}
            />
          )}

          <Tabs
            label="Meeting views"
            tabs={[
              { id: 'notes', label: 'Notes' },
              { id: 'transcript', label: 'Transcript' },
            ]}
            active={tab}
            onChange={setTab}
          >
            {tab === 'notes' ? (
              <NotesTab
                meeting={m}
                editable={m.is_owner}
                onOpenEvidence={openEvidence}
                onSeekMedia={handleSeekMedia}
                decisionActions={(did) => {
                  if (!m.is_owner) return null
                  const d = m.decisions.find((x) => x.id === did)
                  return d ? <DecisionConfirm meetingId={m.id} decision={d} /> : null
                }}
                actionItems={
                  <ActionItemsSection
                    meeting={m}
                    onOpenEvidence={openEvidence}
                    onSeekMedia={handleSeekMedia}
                  />
                }
              />
            ) : (
              <TranscriptTab
                meetingId={m.id}
                focus={focus}
                speakerNames={m.speaker_names}
                readOnly={!m.is_owner}
                currentTimeMs={currentTimeMs}
                onSeek={handleSeekMedia}
              />
            )}
          </Tabs>
          {tab === 'notes' && <FeedbackWidget meetingId={m.id} />}
          <PrintableNotes meeting={m} />
        </>
      )}
    </article>
  )
}
