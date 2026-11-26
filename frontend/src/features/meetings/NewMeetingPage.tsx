import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState, type DragEvent } from 'react'
import { Controller, useForm, useWatch } from 'react-hook-form'
import { Link, useNavigate } from 'react-router'
import { z } from 'zod'
import { CircleAlert, CircleCheck, FileText, Upload } from 'lucide-react'
import {
  Alert,
  Button,
  buttonClasses,
  Card,
  Checkbox,
  cx,
  Icon,
  Notice,
  Page,
  PageHeader,
  Progress,
  RequirementHint,
  SectionHeader,
  SegmentedControl,
  SelectField,
  TextArea,
  TextField,
} from '../../components/ui'
import { ApiError, createMeeting, getHealth, listTemplates, listWorkspaces } from '../../lib/api'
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
  { value: 'general', label: 'General meeting', desc: 'Summary, decisions and action items.' },
  { value: 'sprint_planning', label: 'Sprint planning or review', desc: 'Sprint goals, committed stories, dependencies and blockers.' },
  { value: 'sales_bant', label: 'Sales discovery or demo', desc: 'Budget, authority, need, timeline, competitors and follow-ups.' },
  { value: 'one_on_one', label: 'One-to-one', desc: 'Feedback, morale, growth goals and commitments on both sides.' },
  { value: 'executive_brief', label: 'Executive or board briefing', desc: 'Strategy, governance, ROI, headcount and business risks.' },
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
  const templatesQuery = useQuery({ queryKey: ['templates'], queryFn: listTemplates, staleTime: 60_000 })
  const templateOptions = templatesQuery.data?.items?.length
    ? templatesQuery.data.items.map((t) => ({
        value: t.slug,
        label: t.is_builtin ? t.name : `${t.name} (Custom)`,
        desc: t.description || 'Custom extraction template.',
      }))
    : TEMPLATES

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
  const [titleValue, consentValue] = useWatch({ control, name: ['title', 'consent'] })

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

  const missing = [
    ...(!titleValue?.trim() ? ['add a title'] : []),
    ...(!hasInput ? [source === 'pasted_text' ? 'paste the transcript' : 'choose a file or record'] : []),
    ...(!consentValue ? ['confirm that everyone agreed to be recorded'] : []),
  ]

  return (
    <Page width="reading" labelledBy="new-title">
      <PageHeader
        id="new-title"
        title="New meeting"
        back={{ to: '/meetings', label: 'Meetings' }}
        description="Upload a recording or a transcript, paste text, or record in the browser."
      />
      <form onSubmit={handleSubmit((v) => upload.mutate(v))} noValidate className="space-y-6">
        {serverError && <Alert kind="error">{serverError}</Alert>}

        <Card as="section" aria-labelledby="details-title" className="space-y-5">
          <SectionHeader id="details-title" title="Details" size="heading" />
          <div className="grid gap-5 sm:grid-cols-[minmax(0,1fr)_12rem]">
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
          </div>
          {(workspaces.data?.length ?? 0) > 0 && (
            <SelectField
              id="meeting-space"
              label="Space"
              value={space}
              onChange={(e) => setSpace(e.target.value)}
              hint="Workspace members can read the meeting; only you can edit it."
            >
              <option value="">Personal (only you)</option>
              {workspaces.data!.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name} (workspace)
                </option>
              ))}
            </SelectField>
          )}
          <div className="space-y-1">
            <SelectField
              id="meeting-template"
              label="Meeting template"
              value={template}
              onChange={(e) => setTemplate(e.target.value)}
              hint={templateOptions.find((t) => t.value === template)?.desc}
            >
              {templateOptions.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </SelectField>
            <p className="text-caption text-muted">
              Need a different structure?{' '}
              <Link to="/templates" className="font-medium text-accent hover:underline">
                Manage templates
              </Link>
            </p>
          </div>
          <Controller
            control={control}
            name="participants"
            render={({ field }) => <ParticipantsInput value={field.value} onChange={field.onChange} />}
          />
        </Card>

        <Card as="section" aria-labelledby="source-title" className="space-y-5">
          <SectionHeader id="source-title" title="Recording or transcript" size="heading" />
          <SegmentedControl
            legend="Input type"
            name="source"
            value={source}
            onChange={(v) => switchSource(v)}
            options={SOURCES.map((x) => ({ value: x.value, label: x.label }))}
          />

          {source === 'pasted_text' ? (
            <TextArea
              label="Transcript text"
              rows={10}
              className="[&_textarea]:font-mono [&_textarea]:text-small"
              placeholder={'Priya: Let’s start.\nRavi: I’ll send the API spec by Friday.'}
              hint={`One line per speaker turn, optionally starting with “Name:”. Up to ${LIMITS.transcriptChars.toLocaleString('en-IN')} characters.`}
              error={errors.text?.message}
              {...register('text')}
            />
          ) : (
            <div className="space-y-3">
              <div
                onDragOver={(e) => {
                  e.preventDefault()
                  setDragging(true)
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={onDrop}
                className={cx(
                  'rounded-lg border-2 border-dashed px-4 py-8 text-center transition-colors duration-(--mw-duration-fade)',
                  dragging ? 'border-accent bg-accent/10' : 'border-border-strong',
                )}
              >
                <span className="mx-auto flex size-11 items-center justify-center rounded-full bg-sunken text-muted">
                  <Icon as={source === 'transcript_file' ? FileText : Upload} />
                </span>
                <p className="mt-3 text-small text-text">Drag and drop a file here, or</p>
                <label className={buttonClasses('secondary', 'md', 'mt-2 cursor-pointer has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent')}>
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
                  <p className="mt-3 inline-flex max-w-full items-center gap-1.5 text-small font-medium text-success" role="status">
                    <Icon as={CircleCheck} size="sm" />
                    <span className="[overflow-wrap:anywhere]">Selected: {file.name}</span>
                  </p>
                )}
              </div>
              {fileError && (
                <p className="flex items-start gap-1.5 text-small text-danger" role="alert">
                  <Icon as={CircleAlert} size="sm" className="mt-0.5" />
                  <span>{fileError}</span>
                </p>
              )}
              {source === 'audio' && <Recorder onRecorded={(f) => void chooseFile(f)} />}
            </div>
          )}

          {(source === 'audio' || source === 'video') && (
            <TextArea
              id="terms"
              label="Names and terms"
              labelSuffix="(optional)"
              rows={3}
              placeholder={'Supabase, FastAPI\nAnita Menon'}
              hint={`${TERMS_HELP} One per line or separated by commas.`}
              error={errors.terms?.message}
              {...register('terms')}
            />
          )}
        </Card>

        <section aria-label="Consent" className="space-y-2">
          <Notice quiet>
            {health.data?.llm_tier === 'free' ? PROVIDER_NOTICE_FREE : PROVIDER_NOTICE}{' '}
            <Link to="/privacy" target="_blank" rel="noopener noreferrer" className="font-medium text-accent underline underline-offset-2">
              Privacy Notice
            </Link>
          </Notice>
          <Checkbox label={CONSENT_LABEL} error={errors.consent?.message} {...register('consent')} />
        </section>

        <div className="space-y-3 border-t border-border pt-5">
          {progress !== null && (
            <div>
              <div className="mb-1.5 flex justify-between text-small text-text">
                <span>Uploading…</span>
                <span className="tabular-nums">{progress}%</span>
              </div>
              <Progress value={progress} label="Upload progress" />
            </div>
          )}
          <Button
            type="submit"
            icon={upload.isPending ? undefined : Upload}
            loading={upload.isPending}
            disabled={!canSubmit}
            aria-describedby={!canSubmit && !upload.isPending ? 'new-missing' : undefined}
            className="w-full sm:w-auto"
          >
            {upload.isPending ? 'Uploading…' : 'Upload and process'}
          </Button>
          {!upload.isPending && <RequirementHint id="new-missing" missing={missing} className="mt-0" />}
        </div>
      </form>
    </Page>
  )
}
