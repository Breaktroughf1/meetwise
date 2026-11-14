import type { MeetingStatusValue, TaskStatus } from '../lib/types'

// Status is always shown with text and an icon, never colour alone (CLAUDE.md rule 10).
const MEETING: Record<MeetingStatusValue, { label: string; icon: string; style: string }> = {
  draft: { label: 'Draft', icon: '○', style: 'bg-slate-100 text-slate-700' },
  uploaded: { label: 'Uploaded', icon: '↑', style: 'bg-sky-100 text-sky-800' },
  transcribing: { label: 'Transcribing', icon: '◔', style: 'bg-sky-100 text-sky-800' },
  analyzing: { label: 'Analysing', icon: '◑', style: 'bg-violet-100 text-violet-800' },
  completed: { label: 'Completed', icon: '✓', style: 'bg-emerald-100 text-emerald-800' },
  failed: { label: 'Failed', icon: '✕', style: 'bg-red-100 text-red-800' },
}

export function StatusBadge({ status }: { status: MeetingStatusValue }) {
  const s = MEETING[status]
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${s.style}`}>
      <span aria-hidden="true">{s.icon}</span>
      {s.label}
    </span>
  )
}

const TASK: Record<TaskStatus, { label: string; icon: string }> = {
  pending: { label: 'Pending', icon: '○' },
  in_progress: { label: 'In progress', icon: '◑' },
  completed: { label: 'Completed', icon: '✓' },
}

export function taskStatusLabel(status: TaskStatus): string {
  return TASK[status].label
}

export function TaskStatusText({ status }: { status: TaskStatus }) {
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap text-sm">
      <span aria-hidden="true">{TASK[status].icon}</span>
      {TASK[status].label}
    </span>
  )
}

export function NeedsReviewChip() {
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-900">
      <span aria-hidden="true">⚠</span>Needs review
    </span>
  )
}

export function ConfirmedChip() {
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full border border-emerald-300 bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-900">
      <span aria-hidden="true">✓</span>Confirmed
    </span>
  )
}

export function NotSpecified() {
  return <span className="text-slate-500 italic">Not specified</span>
}

export function EditedChip() {
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full border border-slate-300 bg-slate-50 px-2 py-0.5 text-xs font-medium text-slate-700">
      <span aria-hidden="true">✎</span>Edited
    </span>
  )
}
