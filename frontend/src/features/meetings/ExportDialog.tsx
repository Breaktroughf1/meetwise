import { useMutation } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState } from 'react'
import { Alert, Button, Checkbox } from '../../components/ui'
import { exportChatText, exportMarkdown, exportMeeting, exportMeetingTasks } from '../../lib/api'
import { saveFile } from '../../lib/download'
import type { MeetingDetail } from '../../lib/types'
import { NotesTab } from './NotesTab'

/** S-09 Export preview (EXP-01..03): the notes as they will be exported, and four actions. */
export function ExportDialog({ meeting, onClose }: { meeting: MeetingDetail; onClose: () => void }) {
  const id = useId()
  const closeRef = useRef<HTMLButtonElement>(null)
  const [includeUnconfirmed, setIncludeUnconfirmed] = useState(true)
  const [done, setDone] = useState('')

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    closeRef.current?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
      previous?.focus?.()
    }
  }, [onClose])

  const flash = (message: string) => {
    setDone(message)
    setTimeout(() => setDone(''), 2500)
  }
  const pdf = useMutation({
    mutationFn: () => exportMeeting(meeting.id, 'pdf', includeUnconfirmed),
    onSuccess: ({ blob, filename }) => saveFile(blob, filename),
  })
  const md = useMutation({
    mutationFn: () => exportMeeting(meeting.id, 'md', includeUnconfirmed),
    onSuccess: ({ blob, filename }) => saveFile(blob, filename),
  })
  const copyMd = useMutation({
    mutationFn: async () => navigator.clipboard.writeText((await exportMarkdown(meeting.id, includeUnconfirmed)).text),
    onSuccess: () => flash('Markdown copied to the clipboard'),
  })
  const copyChat = useMutation({
    mutationFn: async () => navigator.clipboard.writeText(await exportChatText(meeting.id, includeUnconfirmed)),
    onSuccess: () => flash('Chat text copied to the clipboard'),
  })
  const copyGithub = useMutation({
    mutationFn: async () => {
      const resp = await exportMeetingTasks(meeting.id, 'github')
      await navigator.clipboard.writeText(resp.raw_markdown)
    },
    onSuccess: () => flash('GitHub issue markdown copied to clipboard'),
  })
  const copyLinear = useMutation({
    mutationFn: async () => {
      const resp = await exportMeetingTasks(meeting.id, 'linear')
      await navigator.clipboard.writeText(resp.raw_markdown)
    },
    onSuccess: () => flash('Linear issue markdown copied to clipboard'),
  })
  const error = pdf.error ?? md.error ?? copyMd.error ?? copyChat.error ?? copyGithub.error ?? copyLinear.error
  const preview: MeetingDetail = includeUnconfirmed
    ? meeting
    : {
        ...meeting,
        decisions: meeting.decisions.filter((d) => d.confirmed),
        action_items: meeting.action_items.filter((a) => a.confirmed),
      }

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/40 p-4" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={`${id}-t`}
        onClick={(e) => e.stopPropagation()}
        className="flex max-h-[90vh] w-full max-w-3xl flex-col rounded-xl bg-white shadow-xl"
      >
        <div className="flex items-center justify-between border-b border-slate-200 p-4">
          <h2 id={`${id}-t`} className="text-lg font-semibold">
            Export notes
          </h2>
          <Button ref={closeRef} variant="ghost" onClick={onClose} aria-label="Close export">
            <span aria-hidden="true">✕</span>
          </Button>
        </div>
        <div className="flex flex-col gap-3 border-b border-slate-200 p-4">
          <Checkbox
            label="Include unconfirmed items (marked “(unconfirmed)”)"
            checked={includeUnconfirmed}
            onChange={(e) => setIncludeUnconfirmed(e.target.checked)}
          />
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => pdf.mutate()} disabled={pdf.isPending}>
              <span aria-hidden="true">⬇</span> {pdf.isPending ? 'Preparing PDF…' : 'Download PDF'}
            </Button>
            <Button variant="secondary" onClick={() => md.mutate()} disabled={md.isPending}>
              <span aria-hidden="true">⬇</span> Download Markdown
            </Button>
            <Button variant="secondary" onClick={() => copyMd.mutate()} disabled={copyMd.isPending}>
              <span aria-hidden="true">⧉</span> Copy Markdown
            </Button>
            <Button variant="secondary" onClick={() => copyChat.mutate()} disabled={copyChat.isPending}>
              <span aria-hidden="true">⧉</span> Copy for chat
            </Button>
            <Button variant="secondary" onClick={() => copyGithub.mutate()} disabled={copyGithub.isPending}>
              <span aria-hidden="true">🐙</span> Copy GitHub Issues
            </Button>
            <Button variant="secondary" onClick={() => copyLinear.mutate()} disabled={copyLinear.isPending}>
              <span aria-hidden="true">▲</span> Copy Linear Issues
            </Button>
          </div>
          <span role="status" aria-live="polite" className="text-sm text-slate-700">
            {done}
          </span>
          {error && <Alert kind="error">{(error as Error).message}</Alert>}
        </div>
        <div className="overflow-y-auto bg-slate-50 p-4" aria-label="Export preview" role="region">
          <NotesTab meeting={preview} onOpenEvidence={() => undefined} />
        </div>
      </div>
    </div>
  )
}
