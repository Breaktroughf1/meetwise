import { PublicLayout } from '../components/ui'
import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { getHealth } from '../lib/api'
import { GRIEVANCE_EMAIL, GRIEVANCE_NAME, GRIEVANCE_PENDING } from '../lib/legal'
import { PRIVACY_NOTICE_VERSION, PROVIDER_NOTICE, PROVIDER_NOTICE_FREE } from '../lib/messages'

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="mt-6 text-heading font-semibold text-text">{title}</h2>
      <div className="mt-2 space-y-2">{children}</div>
    </section>
  )
}

export function GrievanceContact() {
  return GRIEVANCE_EMAIL ? (
    <p>
      Grievance officer: {GRIEVANCE_NAME || 'MeetWise grievance officer'},{' '}
      <a className="text-accent underline" href={`mailto:${GRIEVANCE_EMAIL}`}>
        {GRIEVANCE_EMAIL}
      </a>
      . We reply within 7 days and resolve within 90 days at the latest.
    </p>
  ) : (
    <p>{GRIEVANCE_PENDING}</p>
  )
}

/** PRV-04: privacy notice (DPDP-aligned draft, docs/15 §4). Needs the owner's legal review and
 * the grievance contact before launch. */
export function PrivacyPage() {
  // AI-03: never claim "not used to train" while Gemini runs on its free tier.
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth, staleTime: 5 * 60_000 })
  const notice = health.data?.llm_tier === 'free' ? PROVIDER_NOTICE_FREE : PROVIDER_NOTICE
  return (
    <PublicLayout>
      <article className="max-w-[68ch]">
      <h1 className="text-display font-semibold">Privacy Notice</h1>
      <p className="mt-1 text-small text-muted">Version {PRIVACY_NOTICE_VERSION} (draft, to be reviewed before launch)</p>
      <div className="mt-2 text-small leading-6 text-text">
        <Part title="What we collect">
          <p>
            Your email address and password (handled by our sign-in provider), your confirmation that you
            are 18 or older, and the meetings you upload: recordings or transcripts, the notes MeetWise
            creates, and your edits. If you join a workspace, its members see your name or email address. If you
            join the pricing waitlist, we keep the plan you chose.
          </p>
          <p>
            We also record product events without any meeting content (for example "notes viewed" or
            "export: PDF"), linked to a pseudonymous code instead of your account, to improve MeetWise.
          </p>
        </Part>
        <Part title="Why">
          <p>
            Only to provide MeetWise: transcribe meetings, write notes, find and share them, remind you of
            tasks you chose to receive reminders for, and keep the service secure. No advertising, and we
            do not sell your data.
          </p>
        </Part>
        <Part title="Who processes it">
          <p>
            {notice} Data is stored with Supabase (database, sign-in and file storage); the app runs on
            Render and Vercel; emails are sent through Resend. These providers process data on our behalf
            and may do so outside India.
          </p>
        </Part>
        <Part title="How long we keep it">
          <p>
            Recordings are deleted 30 days after processing by default (you can choose 7 days or keep them
            in Settings). Transcripts and notes stay until you delete the meeting or your account. Share
            links stop working when they expire or you turn them off. Product events are deleted after
            180 days.
          </p>
        </Part>
        <Part title="People in your meetings">
          <p>
            Only upload meetings whose participants know they are being recorded and transcribed. You are
            responsible for this when you upload. A participant can ask for a meeting to be removed through
            the grievance contact below.
          </p>
        </Part>
        <Part title="Your rights">
          <p>
            You can see and correct everything in MeetWise, download a copy of your data, delete any meeting,
            turn off reminder emails, and delete your account (Settings), which deletes all your meetings, notes and files. Withdrawing
            consent means deleting your account. MeetWise is only for people aged 18 or older.
          </p>
        </Part>
        <Part title="Security and incidents">
          <p>
            Data is encrypted in transit and at rest, each account can only reach its own data, and access
            is logged without meeting content. If a breach affects you, we will tell you without delay and
            report it as the law requires.
          </p>
        </Part>
        <Part title="Grievance contact">
          <GrievanceContact />
        </Part>
        <p className="mt-6">
          See also the{' '}
          <Link to="/terms" className="text-accent underline">
            Terms of use
          </Link>
          .
        </p>
      </div>
      </article>
    </PublicLayout>
  )
}
