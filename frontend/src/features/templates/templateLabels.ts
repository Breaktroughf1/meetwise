import type { MeetingTemplate } from '../../lib/types'

export const FALLBACK_TEMPLATES: { slug: string; name: string; description: string }[] = [
  { slug: 'general', name: 'General meeting', description: 'Balanced summary, decisions, action items and open questions.' },
  { slug: 'sprint_planning', name: 'Sprint planning or review', description: 'Sprint goals, committed stories, technical dependencies and blockers.' },
  { slug: 'sales_bant', name: 'Sales discovery or demo', description: 'Budget, authority, need, timeline (BANT), objections and follow-ups.' },
  { slug: 'one_on_one', name: 'One-to-one', description: 'Feedback, morale, career growth goals and mutual commitments.' },
  { slug: 'executive_brief', name: 'Executive or board briefing', description: 'Strategy, governance, ROI, headcount and business risks.' },
]

/** Resolve a human-readable label for a meeting template slug (built-in or user custom). */
export function templateLabel(slug: string | undefined | null, templates?: MeetingTemplate[]): string {
  const key = (slug || 'general').trim()
  const match = templates?.find((t) => t.slug === key)
  if (match) return match.name
  const fallback = FALLBACK_TEMPLATES.find((t) => t.slug === key)
  if (fallback) return fallback.name
  return key
    .replace(/[_-]+/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase())
}
