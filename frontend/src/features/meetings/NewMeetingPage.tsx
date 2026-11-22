import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState, type DragEvent } from 'react'
import { Controller, useForm, useWatch } from 'react-hook-form'
import { Link, useNavigate } from 'react-router'
import { z } from 'zod'
import { Alert, Button, Checkbox, TextField } from '../../components/ui'
import { ApiError, createMeeting, getHealth, listWorkspaces } from '../../lib/api'
import { addDays, isoDate } from '../../lib/dates'
import {
  CONSENT_LABEL,
  LIMITS,
  PROVIDER_NOTICE,
  PROVIDER_NOTICE_FREE,
  TERMS_HELP,
  TERMS_INVALID,
} from '../../lib/messages'
import { parseTerms, termsAreValid } from '../../lib/vocabulary'
import {
  checkAudioFile,
  checkDuration,
  checkTranscriptFile,
  checkVideoFile,
  readAudioDuration,
  readVideoDuration,
} from './fileChecks'
import { ParticipantsInput } from './ParticipantsInput'
import { Recorder } from './Recorder'

type Source = 'audio' | 'video' | 'transcript_file' | 'pasted_text'

const SOURCES: { value: Source; label: string }[] = [
  { value: 'audio', label: 'Audio file' },
  { value: 'video', label: 'Video file' },
  { value: 'transcript_file', label: 'Transcript file' },
  { value: 'pasted_text', label: 'Paste text' },
]

export const TEMPLATES: { value: string; label: string; desc: string }[] = [
  { value: 'general', label: 'General Meeting', desc: 'Standard executive summary, decisions, and action items.' },
  { value: 'sprint_planning', label: 'Sprint Planning & Agile Review', desc: 'Sprint goals, user story commitments, dependencies, and blockers.' },
  { value: 'sales_bant', label: 'Sales Discovery & Demo (BANT)', desc: 'Budget, Authority, Need, Timeline, competitor notes, and follow-ups.' },
  { value: 'one_on_one', label: '1-on-1 Career & Check-in', desc: 'Performance feedback, morale, growth goals, and mutual commitments.' },
  { value: 'executive_brief', label: 'Executive & Board Briefing', desc: 'Strategic governance, ROI metrics, headcount, and business risks.' },
]

const schema = z.object({
  title: z.string().trim().min(1, 'Enter a title.').max(120, 'Use 120 characters or fewer.'),
  meetingDate: z
    .string()
    .min(1, 'Choose the meeting date.')
    .refine((d) => d <= isoDate(addDays(new Date(), 1)), 'The date can be at most tomorrow.'),
  participants: z.array(z.string()).max(20),
  terms: z.string().max(5000, TERMS_INVALID).refine((v) => termsAreValid(parseTerms(v)), TERMS_INVALID),
  consent: z.literal(true, { error: 'Please confirm before uploading.' }),
  text: z.string().max(LIMITS.transcriptChars, 'This text is too long.').optional(),
})
type FormValues = z.input<typeof schema>

export function NewMeetingPage() {
  // Same query as the app shell; tells us whether Gemini runs on its free tier (AI-03).
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth, staleTime: 5 * 60_000 })
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const fileInput = useRef<HTMLInputElement>(null)
  const [source, setSource] = useState<Source>('audio')
  const [file, setFile] = useState<File | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const [progress, setProgress] = useState<number | null>(null)
  const [space, setSpace] = useState('') // TEAM-03: '' = Personal
  const [template, setTemplate] = useState('general')
  const workspaces = useQuery({ queryKey: ['workspaces'], queryFn: listWorkspaces })

  const {
    register,
    control,
    handleSubmit,
    setValue,
    formState: { errors, isValid },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    mode: 'onChange',
    defaultValues: { title: '', meetingDate: isoDate(new Date()), participants: [], terms: '', text: '' },
  })
  const text = useWatch({ control, name: 'text' }) ?? ''

  const upload = useMutation({
    mutationFn: (values: FormValues) =>
      createMeeting(
        {
          title: values.title.trim(),
          meetingDate: values.meetingDate,
          participants: values.participants,
          terms: parseTerms(values.terms),
          sourceType: source,
          consent: values.consent === true,
          file,
          text: values.text,
          workspaceId: space || null,
          template,
        },
        setProgress,
      ),
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: ['meetings'] })
      navigate(`/meetings/${created.id}`)
    },
    onSettled: () => setProgress(null),
  })

  async function chooseFile(next: File | null) {
    setFile(null)
    setFileError(null)
    if (!next) return
    const error =
      source === 'audio'
        ? checkAudioFile(next)
        : source === 'video'
        ? checkVideoFile(next)
        : checkTranscriptFile(next)
    if (error) {
      setFileError(error)
      return
    }
    if (source === 'audio') {
      const tooLong = checkDuration(await readAudioDuration(next))
      if (tooLong) {
        setFileError(tooLong)
        return
      }
    } else if (source === 'video') {
      const tooLong = checkDuration(await readVideoDuration(next))
      if (tooLong) {
        setFileError(tooLong)
        return
      }
    }
    setFile(next)
  }

  function switchSource(next: Source) {
    setSource(next)
    if (next !== 'audio' && next !== 'video') setValue('terms', '', { shouldValidate: true }) // audio & video (FSD S-04)
    setFile(null)
    setFileError(null)
    if (fileInput.current) fileInput.current.value = ''
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    setDragging(false)
    void chooseFile(e.dataTransfer.files[0] ?? null)
  }

  const hasInput = source === 'pasted_text' ? text.trim().length > 0 : file !== null
  const canSubmit = isValid && hasInput && !upload.isPending
  const accept =
    source === 'audio'
      ? '.mp3,.wav,.m4a,audio/mpeg,audio/wav,audio/mp4'
      : source === 'video'
      ? '.mp4,.webm,.mov,.mkv,video/mp4,video/webm,video/quicktime,video/x-matroska'
      : '.txt,.docx,.vtt,.srt,text/plain,text/vtt,application/vnd.openxmlformats-officedocument.wordprocessingml.document'
  const limitsText =
    source === 'audio'
      ? `MP3, WAV, M4A up to ${LIMITS.audioMb} MB and ${LIMITS.audioMin} minutes`
      : source === 'video'
      ? `MP4, WebM, MOV, MKV up to ${LIMITS.audioMb} MB and ${LIMITS.audioMin} minutes`
      : `TXT, DOCX, VTT, SRT up to ${LIMITS.transcriptMb} MB`
  const serverError = upload.error instanceof ApiError ? upload.error.message : upload.error ? String(upload.error) : null

  return (
    <section aria-labelledby="new-title" className="max-w-2xl">
      <h1 id="new-title" className="text-title font-semibold">
        New meeting
      </h1>
      <form onSubmit={handleSubmit((v) => upload.mutate(v))} noValidate className="mt-6 space-y-5">
        {serverError && <Alert kind="error">{serverError}</Alert>}
        <TextField
          label="Title"
          placeholder="Sprint planning – week 3"
          maxLength={120}
          error={errors.title?.message}
          {...register('title')}
        />
        <TextField
          label="Meeting date"
          type="date"
          max={isoDate(addDays(new Date(), 1))}
          error={errors.meetingDate?.message}
          {...register('meetingDate')}
        />
        {(workspaces.data?.length ?? 0) > 0 && (
          <div>
            <label htmlFor="meeting-space" className="block text-small font-medium text-text">
              Space
            </label>
            <select
              id="meeting-space"
              value={space}
              onChange={(e) => setSpace(e.target.value)}
              aria-describedby="meeting-space-hint"
              className="mt-1 block w-full rounded-md border border-border-strong bg-surface px-3 py-2 text-small"
            >
              <option value="">Personal (only you)</option>
              {workspaces.data!.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name} (workspace)
                </option>
              ))}
            </select>
            <p id="meeting-space-hint" className="mt-1 text-caption text-muted">
              Workspace members can read the meeting; only you can edit it.
            </p>
          </div>
        )}
        <div>
          <label htmlFor="meeting-template" className="block text-small font-medium text-text">
            Meeting Template
          </label>
          <select
            id="meeting-template"
            value={template}
            onChange={(e) => setTemplate(e.target.value)}
            aria-describedby="meeting-template-hint"
            className="mt-1 block w-full rounded-md border border-border-strong bg-surface px-3 py-2 text-small"
          >
            {TEMPLATES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
          <p id="meeting-template-hint" className="mt-1 text-caption text-muted">
            {TEMPLATES.find((t) => t.value === template)?.desc}
          </p>
        </div>

        <Controller
          control={control}
          name="participants"
          render={({ field }) => <ParticipantsInput value={field.value} onChange={field.onChange} />}
        />

        <fieldset>
          <legend className="text-small font-medium text-text">Input type</legend>
          <div className="mt-1 inline-flex rounded-md border border-border-strong bg-surface p-1" role="radiogroup">
            {SOURCES.map((s) => (
              <label
                key={s.value}
                className={`cursor-pointer rounded-sm px-3 py-1.5 text-small has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent ${
                  source === s.value ? 'bg-accent text-on-accent' : 'text-text hover:bg-sunken'
                }`}
              >
                <input
                  type="radio"
                  name="source"
                  value={s.value}
                  checked={source === s.value}
                  onChange={() => switchSource(s.value)}
                  className="sr-only"
                />
                {s.label}
              </label>
            ))}
          </div>
        </fieldset>

        {source === 'pasted_text' ? (
          <div>
            <label htmlFor="paste" className="block text-small font-medium text-text">
              Transcript text
            </label>
            <textarea
              id="paste"
              rows={10}
              aria-describedby="paste-hint"
              aria-invalid={errors.text ? true : undefined}
              placeholder={'Priya: Let’s start.\nRavi: I’ll send the API spec by Friday.'}
              className="mt-1 block w-full rounded-md border border-border-strong bg-surface px-3 py-2 font-mono text-small"
              {...register('text')}
            />
            <p id="paste-hint" className="mt-1 text-caption text-muted">
              One line per speaker turn, optionally starting with “Name:”. Up to{' '}
              {LIMITS.transcriptChars.toLocaleString('en-IN')} characters.
            </p>
            {errors.text && <p className="mt-1 text-small text-danger">⚠ {errors.text.message}</p>}
          </div>
        ) : (
          <div>
            <div
              onDragOver={(e) => {
                e.preventDefault()
                setDragging(true)
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
              className={`rounded-lg border-2 border-dashed p-6 text-center ${
                dragging ? 'border-accent bg-accent/10' : 'border-border-strong bg-surface'
              }`}
            >
              <p className="text-small text-text">Drag and drop a file here, or</p>
              <label className="mt-2 inline-block cursor-pointer rounded-md border border-border-strong bg-surface px-4 py-2 text-small font-medium hover:bg-sunken has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent">
                Browse files
                <input
                  ref={fileInput}
                  type="file"
                  accept={accept}
                  className="sr-only"
                  aria-describedby="file-limits"
                  onChange={(e) => void chooseFile(e.target.files?.[0] ?? null)}
                />
              </label>
              <p id="file-limits" className="mt-2 text-caption text-muted">
                {limitsText}
              </p>
              {file && (
                <p className="mt-3 text-small text-text" role="status">
                  <span aria-hidden="true">✓ </span>Selected: {file.name}
                </p>
              )}
            </div>
            {fileError && (
              <p className="mt-2 text-small text-danger" role="alert">
                <span aria-hidden="true">⚠ </span>
                {fileError}
              </p>
            )}
            {source === 'audio' && (
              <div className="mt-3">
                <Recorder onRecorded={(f) => void chooseFile(f)} />
              </div>
            )}
          </div>
        )}

        {(source === 'audio' || source === 'video') && (
          <div>
            <label htmlFor="terms" className="block text-small font-medium text-text">
              Names and terms (optional)
            </label>
            <textarea
              id="terms"
              rows={3}
              aria-describedby="terms-hint"
              aria-invalid={errors.terms ? true : undefined}
              placeholder={'Supabase, FastAPI\nAnita Menon'}
              className="mt-1 block w-full rounded-md border border-border-strong bg-surface px-3 py-2 text-small"
              {...register('terms')}
            />
            <p id="terms-hint" className="mt-1 text-caption text-muted">
              {TERMS_HELP} One per line or separated by commas.
            </p>
            {errors.terms && <p className="mt-1 text-small text-danger">⚠ {errors.terms.message}</p>}
          </div>
        )}

        <Alert kind="info">
          {health.data?.llm_tier === 'free' ? PROVIDER_NOTICE_FREE : PROVIDER_NOTICE}{' '}
          <Link to="/privacy" target="_blank" rel="noopener noreferrer" className="underline">
            Privacy Notice
          </Link>
        </Alert>

        <Checkbox label={CONSENT_LABEL} error={errors.consent?.message} {...register('consent')} />

        {progress !== null && (
          <div>
            <div className="flex justify-between text-small text-text">
              <span>Uploading…</span>
              <span>{progress}%</span>
            </div>
            <progress className="mt-1 h-2 w-full accent-accent" value={progress} max={100} aria-label="Upload progress">
              {progress}%
            </progress>
          </div>
        )}

        <Button type="submit" disabled={!canSubmit}>
          {upload.isPending ? 'Uploading…' : 'Upload and process'}
        </Button>
      </form>
    </section>
  )
}
