import { Link } from 'react-router'
import { message } from '../lib/messages'

export function NotFoundPage() {
  return (
    <section className="p-6 text-center">
      <h1 className="text-heading font-semibold">{message('E-GEN-02')}</h1>
      <Link to="/" className="mt-4 inline-block text-accent underline">
        Back to dashboard
      </Link>
    </section>
  )
}
