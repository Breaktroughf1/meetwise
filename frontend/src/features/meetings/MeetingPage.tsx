import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useParams } from 'react-router'
import { StatusBadge } from '../../components/badges'
import { Tabs } from '../../components/Tabs'
import { CalendarDays, Clock, LayoutTemplate, Paperclip, RotateCw, Users } from 'lucide-react'
import { Alert, Button, Chip, cx, Icon, LoadingRegion, Notice, PageHeader, Progress, Skeleton } from '../../components/ui'
import { useMediaQuery } from '../../lib/useMediaQuery'
import { ApiError, getMeeting, getMeetingStatus, listTemplates, retryMeeting } from '../../lib/api'
import { duration, formatDate } from '../../lib/dates'
import type { MeetingDetail } from '../../lib/types'
import { NotFoundPage } from '../../pages/NotFoundPage'
import { templateLabel } from '../templates/templateLabels'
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
  const wide = useMediaQuery('(min-width: 1280px)') // direction B: transcript pane beside the notes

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

  const templatesQuery = useQuery({ queryKey: ['templates'], queryFn: listTemplates, staleTime: 60_000 })

  if (meeting.isLoading)
    return (
      <LoadingRegion label="Loading meeting" className="mx-auto max-w-4xl space-y-6">
        <Skeleton className="h-4 w-24" />
        <Skeleton className="h-9 w-3/4" />
        <Skeleton className="h-4 w-1/2" />
        <div className="space-y-3 pt-6">
          <Skeleton className="h-7 w-40" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-11/12" />
          <Skeleton className="h-4 w-2/3" />
        </div>
      </LoadingRegion>
    )
  if (meeting.error) {
    if (meeting.error instanceof ApiError && meeting.error.status === 404) return <NotFoundPage />
    return (
      <Notice
        tone="danger"
        title="This meeting couldn’t load."
        action={
          <Button size="sm" variant="secondary" icon={RotateCw} onClick={() => void meeting.refetch()}>
            Try again
          </Button>
        }
      >
        {(meeting.error as Error).message}
      </Notice>
    )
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
    // REV-06: show the segment and highlight it for 3 s; on wide screens the transcript pane is
    // already beside the notes, so stay on Notes.
    if (!wide) setTab('transcript')
    setFocus((prev) => ({ idx, nonce: (prev?.nonce ?? 0) + 1 }))
  }

  function handleSeekMedia(ms: number) {
    playerRef.current?.seekTo(ms, true)
  }

  const hasMedia = m.source_type === 'audio' || m.source_type === 'video'

  const reviewItems = [...m.decisions, ...m.action_items]
  const checked = reviewItems.filter((x) => x.confirmed || !x.needs_review).length
  const transcript = (
    <TranscriptTab
      meetingId={m.id}
      focus={focus}
      speakerNames={m.speaker_names}
      readOnly={!m.is_owner}
      currentTimeMs={currentTimeMs}
      onSeek={handleSeekMedia}
    />
  )
  const notes = (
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
      actionItems={<ActionItemsSection meeting={m} onOpenEvidence={openEvidence} onSeekMedia={handleSeekMedia} />}
    />
  )

  return (
    <article aria-labelledby="meeting-title" className={cx('mx-auto w-full space-y-6', wide && completed ? 'max-w-7xl' : 'max-w-4xl')}>
      <PageHeader
        id="meeting-title"
        title={m.title}
        back={{ to: '/meetings', label: 'Meetings' }}
        meta={
          <>
            <span className="inline-flex items-center gap-1 tabular-nums">
              <Icon as={CalendarDays} size="sm" />
              {formatDate(m.meeting_date)}
            </span>
            {m.duration_seconds ? (
              <span className="inline-flex items-center gap-1 tabular-nums">
                <Icon as={Clock} size="sm" />
                {duration(m.duration_seconds)}
              </span>
            ) : null}
            {m.original_filename && (
              <span className="inline-flex min-w-0 items-center gap-1">
                <Icon as={Paperclip} size="sm" />
                <span className="[overflow-wrap:anywhere]">{m.original_filename}</span>
              </span>
            )}
            <StatusBadge status={completed ? 'completed' : current.status} />
            {m.template && m.template !== 'general' && (
              <Chip tone="accent" icon={LayoutTemplate}>
                {templateLabel(m.template, templatesQuery.data?.items)}
              </Chip>
            )}
            {m.workspace_name && (
              <Chip icon={Users}>
                {m.workspace_name}
                {!m.is_owner && ' · read only'}
              </Chip>
            )}
          </>
        }
        actions={slots.headerActions ? slots.headerActions(m) : <MeetingActions meeting={m} />}
      />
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
          <div className="space-y-3">
            {needsAttention(m) && (
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <Notice quiet className="sm:max-w-xl">
                  {AI_BANNER}
                </Notice>
                {reviewItems.length > 0 && (
                  <div className="w-full shrink-0 sm:w-56">
                    <p className="mb-1.5 text-caption text-muted tabular-nums">
                      {checked} of {reviewItems.length} items checked
                    </p>
                    <Progress value={checked} max={reviewItems.length} tone="success" label={`${checked} of ${reviewItems.length} items checked`} />
                  </div>
                )}
              </div>
            )}
            {m.is_sample && (
              <p role="note" className="text-caption text-muted">
                This is a sample meeting from a made-up script. Explore it, edit it or delete it whenever you like.
              </p>
            )}
          </div>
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
          {wide ? (
            <div className="grid grid-cols-[minmax(0,1fr)_26rem] items-start gap-10">
              <div className="min-w-0">
                {notes}
                <div className="mt-8">
                  <FeedbackWidget meetingId={m.id} />
                </div>
              </div>
              <aside
                aria-label="Transcript"
                className="sticky top-6 max-h-[calc(100dvh-var(--spacing)*12)] overflow-y-auto rounded-lg bg-surface p-4 shadow-1"
              >
                <h2 className="mb-3 text-heading font-semibold">Transcript</h2>
                {transcript}
              </aside>
            </div>
          ) : (
            <>
              <Tabs
                label="Meeting views"
                tabs={[
                  { id: 'notes', label: 'Notes' },
                  { id: 'transcript', label: 'Transcript' },
                ]}
                active={tab}
                onChange={setTab}
              >
                {tab === 'notes' ? notes : transcript}
              </Tabs>
              {tab === 'notes' && <FeedbackWidget meetingId={m.id} />}
            </>
          )}
          <PrintableNotes meeting={m} />
        </>
      )}
    </article>
  )
}
