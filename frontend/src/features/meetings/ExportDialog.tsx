import { Copy, Download, FileDown, MessageSquare } from 'lucide-react'
import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { Alert, Button, Checkbox, Dialog } from '../../components/ui'
import { exportChatText, exportMarkdown, exportMeeting, exportMeetingTasks } from '../../lib/api'
import { saveFile } from '../../lib/download'
import type { MeetingDetail } from '../../lib/types'
import { NotesTab } from './NotesTab'

/** S-09 Export preview (EXP-01..03): the notes as they will be exported, and four actions. */
export function ExportDialog({ meeting, onClose }: { meeting: MeetingDetail; onClose: () => void }) {
  const [includeUnconfirmed, setIncludeUnconfirmed] = useState(true)
  const [done, setDone] = useState('')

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
    <Dialog title="Export notes" size="xl" onClose={onClose} closeLabel="Close export">
      <div className="space-y-4">
        <Checkbox
          label="Include unconfirmed items (marked “(unconfirmed)”)"
          checked={includeUnconfirmed}
          onChange={(e) => setIncludeUnconfirmed(e.target.checked)}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <fieldset>
            <legend className="text-caption font-semibold text-muted">Download</legend>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button icon={FileDown} onClick={() => pdf.mutate()} loading={pdf.isPending}>
                {pdf.isPending ? 'Preparing PDF…' : 'Download PDF'}
              </Button>
              <Button variant="secondary" icon={Download} onClick={() => md.mutate()} loading={md.isPending}>
                Download Markdown
              </Button>
            </div>
          </fieldset>
          <fieldset>
            <legend className="text-caption font-semibold text-muted">Copy to the clipboard</legend>
            <div className="mt-2 flex flex-wrap gap-2">
              <Button variant="secondary" icon={Copy} onClick={() => copyMd.mutate()} loading={copyMd.isPending}>
                Copy Markdown
              </Button>
              <Button variant="secondary" icon={MessageSquare} onClick={() => copyChat.mutate()} loading={copyChat.isPending}>
                Copy for chat
              </Button>
              <Button variant="secondary" icon={Copy} onClick={() => copyGithub.mutate()} loading={copyGithub.isPending}>
                Copy GitHub Issues
              </Button>
              <Button variant="secondary" icon={Copy} onClick={() => copyLinear.mutate()} loading={copyLinear.isPending}>
                Copy Linear Issues
              </Button>
            </div>
          </fieldset>
        </div>
        <p role="status" aria-live="polite" className="min-h-5 text-small font-medium text-success">
          {done}
        </p>
        {error && <Alert kind="error">{(error as Error).message}</Alert>}
        <section aria-label="Export preview" role="region" className="rounded-md bg-canvas p-4 sm:p-6">
          <p className="mb-4 text-caption font-semibold text-muted">Preview</p>
          <NotesTab meeting={preview} onOpenEvidence={() => undefined} />
        </section>
      </div>
    </Dialog>
  )
}
