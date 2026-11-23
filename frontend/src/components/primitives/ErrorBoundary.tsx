import { RotateCw } from 'lucide-react'
import type { ErrorInfo, ReactNode } from 'react'
import { Component } from 'react'
import { buttonClasses } from './Button'
import { Notice } from './Notice'

/** Catches render errors so one broken view never blanks the whole app; offers a way back. */
export class ErrorBoundary extends Component<{ children: ReactNode; inline?: boolean }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    void import('@sentry/react')
      .then((s) => s.captureException(error, { extra: { componentStack: info.componentStack } }))
      .catch(() => {})
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <Wrapper inline={this.props.inline}>
        <Notice tone="danger" title="Something went wrong.">
          This page couldn’t be shown. Reload it, or go back to your dashboard. Your meetings are safe.
        </Notice>
        <div className="mt-4 flex flex-wrap gap-2">
          <button type="button" className={buttonClasses('primary', 'md')} onClick={() => window.location.reload()}>
            <RotateCw aria-hidden="true" className="size-4.5" strokeWidth={1.75} />
            Reload page
          </button>
          <a href="/" className={buttonClasses('secondary', 'md')}>
            Go to dashboard
          </a>
        </div>
      </Wrapper>
    )
  }
}

/** Full-page fallback owns <main>; inside the app shell (which has its own <main>) it's a div. */
function Wrapper({ inline, children }: { inline?: boolean | undefined; children: ReactNode }) {
  return inline ? (
    <div className="mx-auto max-w-lg py-10">{children}</div>
  ) : (
    <main id="main" className="mx-auto max-w-lg p-6 pt-16">
      {children}
    </main>
  )
}
