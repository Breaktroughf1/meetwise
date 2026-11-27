import type { MeetingDetail } from '../lib/types'

export function meetingFixture(overrides: Partial<MeetingDetail> = {}): MeetingDetail {
  return {
    id: 'm1',
    title: 'Capstone sprint planning',
    meeting_date: '2026-11-14',
    participants: ['Priya', 'Ravi', 'Anita'],
    status: 'completed',
    source_type: 'audio',
    original_filename: 'demo-sprint-planning.m4a',
    duration_seconds: 300,
    error_stage: null,
    error_code: null,
    error_message: null,
    attempts: 0,
    created_at: '2026-11-14T10:00:00Z',
    processed_at: '2026-11-14T10:02:00Z',
    analysis: {
      overview: 'The team locked the stack.',
      key_points: [{ topic: 'Stack', points: ['FastAPI backend'] }],
      open_questions: ['Does the supervisor want a report template?'],
      provider: 'fake',
      model: 'fake-llm',
      prompt_version: 'analysis-v1.0',
      created_at: '2026-11-14T10:02:00Z',
      edited_sections: [],
    },
    decisions: [
      {
        id: 'd1',
        decision_text: 'Use Supabase.',
        evidence: 'Final answer: Supabase.',
        segment_idx: 1,
        start_ms: 48000,
        needs_review: false,
        confirmed: false,
        edited_by_user: false,
        source: 'ai',
      },
    ],
    action_items: [
      {
        id: 'a1',
        task_text: 'Write the API spec',
        owner: 'Ravi',
        due_date: '2026-11-20',
        due_date_text: 'by Friday',
        status: 'pending',
        evidence: "Yes, I'll send the API spec by Friday.",
        segment_idx: 2,
        start_ms: 72000,
        confidence: 'high',
        needs_review: false,
        confirmed: false,
        edited_by_user: false,
        source: 'ai',
      },
      {
        id: 'a2',
        task_text: 'Update the project slides',
        owner: null,
        due_date: null,
        due_date_text: null,
        status: 'pending',
        evidence: 'someone should update the project slides',
        segment_idx: 3,
        start_ms: 96000,
        confidence: 'medium',
        needs_review: true,
        confirmed: false,
        edited_by_user: false,
        source: 'ai',
      },
    ],
    speaker_names: {},
    workspace_id: null,
    workspace_name: null,
    is_owner: true,
    can_delete: true,
    ...overrides,
  }
}

const seg = (idx: number, start_ms: number, end_ms: number, speaker: string, text: string) => ({
  idx, start_ms, end_ms, speaker, speaker_label: speaker, text, original_text: text, edited: false,
})

export const transcriptFixture = {
  segments: [
    seg(0, 0, 7500, 'Priya', "Okay, let's start."),
    seg(1, 48000, 55000, 'Priya', 'Final answer: Supabase.'),
    seg(2, 72000, 79000, 'Ravi', "Yes, I'll send the API spec by Friday."),
    seg(3, 96000, 99000, 'Priya', 'Also, someone should update the project slides.'),
  ],
}

/** Unsigned JWT-shaped string with the given claims (only the payload is read client-side). */
export function jwtWith(claims: object): string {
  const b64 = (o: object) => btoa(JSON.stringify(o)).replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_')
  return `${b64({ alg: 'HS256' })}.${b64(claims)}.sig`
}
