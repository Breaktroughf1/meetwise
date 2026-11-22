// Development-only gallery of every primitive state (open /primitives.html on the dev server;
// ?theme=dark|light, ?open=dialog|sheet|confirm|menu|toast). Not part of the production build.
import '../index.css'
import { Clock, Download, FileText, Pencil, Plus, Share2, Trash, Upload } from 'lucide-react'
import { StrictMode, useEffect, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { ConfirmedChip, EditedChip, NeedsReviewChip, NotSpecified, StatusBadge, TaskStatusText } from '../components/badges'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { Tabs } from '../components/Tabs'
import {
  Button,
  Card,
  Checkbox,
  Chip,
  Dialog,
  EmptyState,
  IconButton,
  LoadingRegion,
  Menu,
  Notice,
  Progress,
  RadioGroup,
  Receipt,
  ReceiptAction,
  SectionHeader,
  SegmentedControl,
  SelectField,
  Skeleton,
  Spinner,
  TextArea,
  TextField,
  ToastProvider,
  useToast,
} from '../components/ui'
import { applyTheme } from '../lib/theme'

const params = new URLSearchParams(location.search)
const theme = params.get('theme')
applyTheme(theme === 'dark' || theme === 'light' ? theme : 'system')
const open = params.get('open')

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="border-t border-border py-8">
      <h2 className="text-caption font-semibold tracking-wide text-muted uppercase">{title}</h2>
      <div className="mt-4 flex flex-wrap items-start gap-4">{children}</div>
    </section>
  )
}

function Gallery() {
  const [seg, setSeg] = useState<'audio' | 'video' | 'file' | 'paste'>('audio')
  const [seg3, setSeg3] = useState<'notes' | 'transcript' | 'media'>('notes')
  const [ret, setRet] = useState<'7' | '30' | 'keep'>('30')
  const [tab, setTab] = useState('notes')
  const [dialog, setDialog] = useState(open)
  const toast = useToast()
  useEffect(() => {
    if (open === 'toast') toast({ tone: 'success', message: 'Link copied to the clipboard' })
    if (open === 'menu') document.querySelector<HTMLButtonElement>('[aria-haspopup="menu"]')?.click()
    if (open === 'focus') document.querySelector<HTMLButtonElement>('#focus-demo')?.focus()
  }, [toast])

  return (
    <main className="mx-auto max-w-5xl px-4 py-8 sm:px-8">
      <h1 className="text-display font-semibold">Primitives</h1>
      <p className="mt-1 text-small text-muted">Every state of every shared component, on tokens only.</p>

      <Group title="Type scale">
        <div className="space-y-2">
          <p className="text-display font-semibold">Display 32 · Capstone sprint planning</p>
          <p className="text-title font-semibold">Title 24 · Decisions</p>
          <p className="text-heading font-semibold">Heading 18 · Action items</p>
          <p className="text-body">Body 16 · The team met to lock the technology stack.</p>
          <p className="text-small text-muted">Small 14 · 10 Nov 2026 · Priya, Ravi, Anita</p>
          <p className="text-caption text-muted">Caption 12 · Priya · turn 4</p>
        </div>
      </Group>

      <Group title="Buttons">
        <Button icon={Share2}>Primary</Button>
        <Button variant="secondary" icon={Download}>
          Secondary
        </Button>
        <Button variant="ghost" icon={Plus}>
          Ghost
        </Button>
        <Button variant="danger" icon={Trash}>
          Delete meeting
        </Button>
        <Button variant="danger-quiet">Remove</Button>
        <Button size="sm" variant="secondary">
          Small
        </Button>
        <Button disabled>Disabled</Button>
        <Button loading>Saving…</Button>
        <Button id="focus-demo" variant="secondary">
          Focused
        </Button>
        <IconButton label="Edit task" icon={Pencil} />
        <IconButton label="Upload" icon={Upload} variant="secondary" />
        <Menu
          label="More actions"
          items={[
            { label: 'Draft follow-up', icon: FileText, onSelect: () => {} },
            { label: 'Regenerate notes', onSelect: () => {} },
            { label: 'Move to workspace', onSelect: () => {}, disabled: true },
            { label: 'Delete meeting', icon: Trash, tone: 'danger', separated: true, onSelect: () => {} },
          ]}
        />
      </Group>

      <Group title="Fields">
        <TextField className="w-72" label="Title" placeholder="Sprint planning – week 3" />
        <TextField className="w-72" label="Title" defaultValue="Capstone sprint planning" hint="Shown in your meeting list." />
        <TextField className="w-72" label="Title" error="Enter a title." />
        <TextField className="w-72" label="Meeting date" disabled defaultValue="2026-11-10" />
        <TextField className="w-72" label="Participants" labelSuffix="(optional, up to 20)" placeholder="Type a name" trailing={<Button variant="secondary">Add</Button>} />
        <SelectField className="w-72" label="Space" defaultValue="me">
          <option value="me">Personal (only you)</option>
          <option value="team">Capstone team</option>
        </SelectField>
        <TextArea className="w-full max-w-xl" label="Transcript text" hint="One line per speaker turn, optionally starting with “Name:”." defaultValue={'Priya: Okay, let’s start.\nRavi: Sure.'} />
      </Group>

      <Group title="Choices">
        <div className="w-80">
          <Checkbox label="Email me at 8:00 (IST) when tasks are due" defaultChecked />
          <Checkbox label="Keep me signed in on this device" hint="Leave unticked on shared computers." />
          <Checkbox label="Everyone in this recording knows it is being processed" error="Confirm that everyone agreed." />
          <Checkbox label="Disabled option" disabled />
        </div>
        <RadioGroup
          className="w-80"
          legend="Audio retention"
          name="ret"
          value={ret}
          onChange={setRet}
          options={[
            { value: '7', label: '7 days' },
            { value: '30', label: '30 days (default)' },
            { value: 'keep', label: 'Keep until I delete the meeting', hint: 'Transcripts and notes are always kept.' },
          ]}
        />
        <SegmentedControl
          className="w-full max-w-xl"
          legend="Input type"
          name="src"
          value={seg}
          onChange={setSeg}
          options={[
            { value: 'audio', label: 'Audio file' },
            { value: 'video', label: 'Video file' },
            { value: 'file', label: 'Transcript file' },
            { value: 'paste', label: 'Paste text' },
          ]}
        />
        <SegmentedControl
          className="w-80"
          legend="View"
          hideLegend
          name="view"
          value={seg3}
          onChange={setSeg3}
          options={[
            { value: 'notes', label: 'Notes' },
            { value: 'transcript', label: 'Transcript' },
            { value: 'media', label: 'Media', disabled: true },
          ]}
        />
      </Group>

      <Group title="Chips and status">
        <StatusBadge status="completed" />
        <StatusBadge status="analyzing" />
        <StatusBadge status="failed" />
        <StatusBadge status="draft" />
        <NeedsReviewChip />
        <ConfirmedChip />
        <EditedChip />
        <Chip tone="danger" icon={Clock}>
          Overdue
        </Chip>
        <TaskStatusText status="pending" />
        <TaskStatusText status="in_progress" />
        <TaskStatusText status="completed" />
        <NotSpecified />
      </Group>

      <Group title="Receipt (signature)">
        <div className="w-full max-w-xl space-y-6">
          <div>
            <p className="font-medium">Use Supabase (not Firebase) for database, auth and storage.</p>
            <Receipt
              quote="We’ll use Supabase, since it gives us Postgres, auth and storage in one place."
              source="Priya · 02:31"
              action={<ReceiptAction onClick={() => {}}>Show in transcript</ReceiptAction>}
            />
          </div>
          <div>
            <p className="font-medium">Create the wireframes for the dashboard and the meeting page</p>
            <p className="mt-1 flex flex-wrap gap-2 text-small">
              <span className="text-muted">Due</span> <NotSpecified /> <NeedsReviewChip />
            </p>
            <Receipt
              needsReview
              quote="Sure, I’ll do the wireframes. Probably next week sometime."
              source="Anita · 04:12"
              action={<ReceiptAction onClick={() => {}}>Show in transcript</ReceiptAction>}
            />
          </div>
        </div>
      </Group>

      <Group title="Notices">
        <div className="w-full max-w-xl space-y-3">
          <Notice quiet>AI-written from the transcript. Each item shows the line it came from. Check owners and dates before you share.</Notice>
          <Notice tone="info">Meetings are processed on this computer; your content is never used for training.</Notice>
          <Notice tone="success" title="Notes ready">4 decisions and 4 action items.</Notice>
          <Notice tone="warning" title="2 items need review">Nobody took on the slides update.</Notice>
          <Notice tone="danger" title="Processing failed" action={<Button size="sm" variant="secondary">Try again</Button>}>
            The transcript couldn’t be analysed. Try again, or contact support with reference 7f3a.
          </Notice>
        </div>
      </Group>

      <Group title="Surfaces, tabs, empty, loading">
        <Card className="w-full max-w-xl">
          <SectionHeader
            title="Action items"
            count={4}
            actions={
              <>
                <Button size="sm" variant="secondary">
                  Confirm all
                </Button>
                <Button size="sm" variant="ghost" icon={Plus}>
                  Add
                </Button>
              </>
            }
          />
          <p className="mt-3 text-small text-muted">Card with a section header.</p>
        </Card>
        <div className="w-full max-w-xl">
          <Tabs label="Meeting views" active={tab} onChange={setTab} tabs={[{ id: 'notes', label: 'Notes' }, { id: 'transcript', label: 'Transcript' }]}>
            <p className="text-small text-muted">Panel: {tab}</p>
          </Tabs>
        </div>
        <EmptyState
          className="w-full max-w-xl"
          icon={FileText}
          title="No meetings yet"
          action={<Button icon={Plus}>New meeting</Button>}
        >
          Upload a recording or transcript, paste text, or record in the browser.
        </EmptyState>
        <LoadingRegion label="Loading meetings" className="w-full max-w-xl space-y-3">
          {[0, 1, 2].map((i) => (
            <div key={i} className="rounded-lg bg-surface p-4 shadow-1">
              <Skeleton className="h-4 w-2/3" />
              <Skeleton className="mt-2 h-3 w-1/3" />
            </div>
          ))}
        </LoadingRegion>
        <div className="w-full max-w-xl space-y-3">
          <Spinner label="Loading transcript" />
          <Progress value={62} label="Upload progress" />
          <Progress value={6} max={8} tone="success" label="6 of 8 items checked" />
        </div>
      </Group>

      <Group title="Overlays">
        <Button variant="secondary" onClick={() => setDialog('dialog')}>
          Open dialog
        </Button>
        <Button variant="secondary" onClick={() => setDialog('sheet')}>
          Open sheet
        </Button>
        <Button variant="secondary" onClick={() => setDialog('confirm')}>
          Open confirmation
        </Button>
        <Button variant="secondary" onClick={() => toast({ tone: 'success', message: 'Saved' })}>
          Show toast
        </Button>
      </Group>

      {dialog === 'dialog' && (
        <Dialog
          title="Export notes"
          description="Choose a format. Unconfirmed items are marked."
          onClose={() => setDialog(null)}
          footer={
            <>
              <Button variant="secondary" onClick={() => setDialog(null)}>
                Cancel
              </Button>
              <Button icon={Download}>Download PDF</Button>
            </>
          }
        >
          <Checkbox label="Include unconfirmed items" defaultChecked />
        </Dialog>
      )}
      {dialog === 'sheet' && (
        <Dialog
          variant="sheet"
          title="Edit action item"
          onClose={() => setDialog(null)}
          footer={
            <>
              <Button variant="danger-quiet" icon={Trash} className="mr-auto">
                Delete
              </Button>
              <Button variant="secondary" onClick={() => setDialog(null)}>
                Cancel
              </Button>
              <Button>Save</Button>
            </>
          }
        >
          <div className="space-y-4">
            <TextArea label="Task" defaultValue="Write the API spec for the upload and meeting endpoints" rows={2} />
            <TextField label="Owner" defaultValue="Ravi" hint="Leave empty if nobody was assigned." />
            <TextField label="Due date" type="date" defaultValue="2026-11-13" />
          </div>
        </Dialog>
      )}
      {dialog === 'confirm' && (
        <ConfirmDialog
          title="Delete “Capstone sprint planning”?"
          body="The recording, transcript, notes and tasks will be deleted. This can’t be undone."
          confirmLabel="Delete meeting"
          onConfirm={() => setDialog(null)}
          onCancel={() => setDialog(null)}
        />
      )}
    </main>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ToastProvider>
      <Gallery />
    </ToastProvider>
  </StrictMode>,
)
