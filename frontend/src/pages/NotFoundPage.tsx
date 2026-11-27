import { SearchX } from 'lucide-react'
import { Link } from 'react-router'
import { buttonClasses, EmptyState } from '../components/ui'
import { message } from '../lib/messages'

export function NotFoundPage() {
  return (
    <section className="mx-auto max-w-lg py-10">
      <EmptyState
        icon={SearchX}
        titleAs="h1"
        title={message('E-GEN-02')}
        action={
          <Link to="/" className={buttonClasses('secondary')}>
            Back to dashboard
          </Link>
        }
      >
        The page may have moved, or you may not have access to it.
      </EmptyState>
    </section>
  )
}
