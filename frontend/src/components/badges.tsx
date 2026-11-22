import { AudioLines, Circle, CircleCheck, CircleDashed, CircleDot, CircleX, FileSearch, Pencil, TriangleAlert, Upload } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { MeetingStatusValue, TaskStatus } from '../lib/types'
import { Chip, type ChipTone } from './primitives/Chip'
import { Icon } from './primitives/Icon'

// Status is always shown with text and an icon, never colour alone (CLAUDE.md rule 10).
const MEETING: Record<MeetingStatusValue, { label: string; icon: LucideIcon; tone: ChipTone }> = {
  draft: { label: 'Draft', icon: Circle, tone: 'neutral' },
  uploaded: { label: 'Uploaded', icon: Upload, tone: 'accent' },
  transcribing: { label: 'Transcribing', icon: AudioLines, tone: 'accent' },
  analyzing: { label: 'Analysing', icon: FileSearch, tone: 'accent' },
  completed: { label: 'Completed', icon: CircleCheck, tone: 'success' },
  failed: { label: 'Failed', icon: CircleX, tone: 'danger' },
}

export function StatusBadge({ status }: { status: MeetingStatusValue }) {
  const s = MEETING[status]
  return (
    <Chip tone={s.tone} icon={s.icon}>
      {s.label}
    </Chip>
  )
}

const TASK: Record<TaskStatus, { label: string; icon: LucideIcon }> = {
  pending: { label: 'Pending', icon: CircleDashed },
  in_progress: { label: 'In progress', icon: CircleDot },
  completed: { label: 'Completed', icon: CircleCheck },
}

export function taskStatusLabel(status: TaskStatus): string {
  return TASK[status].label
}

export function TaskStatusText({ status }: { status: TaskStatus }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-small text-text">
      <Icon as={TASK[status].icon} size="sm" className={status === 'completed' ? 'text-success' : 'text-muted'} />
      {TASK[status].label}
    </span>
  )
}

export function NeedsReviewChip() {
  return (
    <Chip tone="warning" icon={TriangleAlert}>
      Needs review
    </Chip>
  )
}

export function ConfirmedChip() {
  return (
    <Chip tone="success" icon={CircleCheck}>
      Confirmed
    </Chip>
  )
}

export function NotSpecified() {
  return <span className="text-muted italic">Not specified</span>
}

export function EditedChip() {
  return (
    <Chip tone="neutral" icon={Pencil}>
      Edited
    </Chip>
  )
}
