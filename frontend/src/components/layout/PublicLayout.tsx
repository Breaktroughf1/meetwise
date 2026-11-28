import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { SourceLink } from '../SourceLink'
import { useAuth } from '../../features/auth/authContext'
import { BrandMark } from './BrandMark'

/** Frame for public pages (pricing, legal, shared notes, unsubscribe): brand, one way in or back,
 * the content column and the legal footer. */
export function PublicLayout({ children, width = 'max-w-3xl' }: { children: ReactNode; width?: string }) {
  const { session } = useAuth()
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="border-b border-border">
        <div className={`mx-auto flex w-full items-center justify-between gap-4 px-4 py-2 sm:px-6 ${width}`}>
          <BrandMark to={session ? '/' : '/login'} />
          <Link to={session ? '/' : '/login'} className="inline-flex min-h-11 items-center text-small font-medium text-accent hover:underline">
            {session ? 'Go to dashboard' : 'Sign in'}
          </Link>
        </div>
      </header>
      <main id="main" className={`mx-auto w-full flex-1 px-4 py-8 sm:px-6 sm:py-12 ${width}`}>
        {children}
      </main>
      <footer className="border-t border-border">
        <div className={`mx-auto flex w-full flex-wrap gap-x-6 gap-y-1 px-4 py-4 text-small text-muted sm:px-6 ${width}`}>
          <Link to="/privacy" className="inline-flex min-h-11 items-center hover:text-text">
            Privacy notice
          </Link>
          <Link to="/terms" className="inline-flex min-h-11 items-center hover:text-text">
            Terms of use
          </Link>
          <Link to="/pricing" className="inline-flex min-h-11 items-center hover:text-text">
            Plans and pricing
          </Link>
          <SourceLink className="inline-flex min-h-11 items-center hover:text-text" />
        </div>
      </footer>
    </div>
  )
}
