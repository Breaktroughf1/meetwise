import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { SourceLink } from '../../components/SourceLink'
import { BrandMark } from '../../components/layout/BrandMark'

/** Sign in, register, reset and two-step screens: one calm column; a card from tablet width up. */
export function AuthLayout({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <main id="main" className="flex flex-1 items-start justify-center px-4 py-10 sm:items-center">
        <div className="w-full max-w-md sm:rounded-lg sm:bg-surface sm:p-8 sm:shadow-1">
          <BrandMark to="/login" />
          <h1 className="mt-4 text-title font-semibold">{title}</h1>
          <div className="mt-6">{children}</div>
        </div>
      </main>
      <footer className="flex flex-wrap justify-center gap-x-6 gap-y-1 px-4 pb-6 text-small text-muted">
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
      </footer>
    </div>
  )
}
