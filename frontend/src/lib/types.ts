// API types (mirror backend/app/schemas/meetings.py).
export type MeetingStatusValue =
  | 'draft'
  | 'uploaded'
  | 'transcribing'
  | 'analyzing'
  | 'completed'
  | 'failed'

export type SourceType = 'audio' | 'video' | 'transcript_file' | 'pasted_text'
export type TaskStatus = 'pending' | 'in_progress' | 'completed'

export type MeetingCreated = { id: string; status: MeetingStatusValue }

export type MeetingSummary = {
  id: string
  title: string
  meeting_date: string
  status: MeetingStatusValue
  source_type: SourceType
  duration_seconds: number | null
  open_tasks: number
  created_at: string
  snippet?: string | null
  workspace_id?: string | null
  is_sample?: boolean
  template?: string
}

export type MeetingTemplate = {
  id: string
  slug: string
  name: string
  description: string
  instructions: string
  is_builtin: boolean
  meeting_count: number
  created_at?: string | null
  updated_at?: string | null
}

export type Topic = { topic: string; points: string[] }

export type Analysis = {
  overview: string
  key_points: Topic[]
  open_questions: string[]
  provider: string
  model: string
  prompt_version: string
  created_at: string
  edited_sections: ('overview' | 'key_points' | 'open_questions')[]
}

export type Decision = {
  id: string
  decision_text: string
  evidence: string | null
  segment_idx: number | null
  start_ms: number | null
  needs_review: boolean
  confirmed: boolean
  edited_by_user: boolean
  source: string
}

export type ActionItem = {
  id: string
  task_text: string
  owner: string | null
  owner_user_id?: string | null
  due_date: string | null
  due_date_text: string | null
  status: TaskStatus
  evidence: string | null
  segment_idx: number | null
  start_ms: number | null
  confidence: 'high' | 'medium' | 'low'
  needs_review: boolean
  confirmed: boolean
  edited_by_user: boolean
  source: string
}

export type MeetingDetail = {
  id: string
  title: string
  meeting_date: string
  participants: string[]
  status: MeetingStatusValue
  source_type: SourceType
  original_filename: string | null
  duration_seconds: number | null
  error_stage: string | null
  error_code: string | null
  error_message: string | null
  attempts: number
  created_at: string
  processed_at: string | null
  analysis: Analysis | null
  decisions: Decision[]
  action_items: ActionItem[]
  speaker_names: Record<string, string>
  workspace_id: string | null
  workspace_name: string | null
  is_owner: boolean
  can_delete: boolean
  is_sample?: boolean
  template?: string
  series_id?: string | null
}

export type MeetingStatus = {
  status: MeetingStatusValue
  stage: string | null
  error_code: string | null
  error_message: string | null
  progress: number
  attempts: number
}

export type Segment = {
  idx: number
  start_ms: number | null
  end_ms: number | null
  speaker: string | null
  speaker_label: string | null
  text: string
  original_text: string
  edited: boolean
}

export type Task = ActionItem & {
  meeting_id: string
  meeting_title: string
  meeting_date: string
  /** S-08: why the task is the viewer's (linked to their account, or the owner name matches theirs). */
  assignment?: 'linked' | 'name' | null
}

// TEAM-01..04 (S-11)
export type WorkspaceRole = 'admin' | 'member'
export type WorkspaceSummary = { id: string; name: string; role: WorkspaceRole; members: number }
export type WorkspaceMember = { user_id: string; role: WorkspaceRole; label: string; is_you: boolean }
export type WorkspaceInvite = { id: string; email: string; expires_at: string }
export type WorkspaceDetail = {
  id: string
  name: string
  role: WorkspaceRole
  members: WorkspaceMember[]
  invites: WorkspaceInvite[]
}
