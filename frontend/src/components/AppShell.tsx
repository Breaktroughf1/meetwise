import type { LucideIcon } from 'lucide-react'
import { FileText, LayoutDashboard, LayoutTemplate, ListChecks, LogOut, Menu as MenuIcon, MessageCircleQuestionMark, Plus, Settings, Tag, UserRound, Users } from 'lucide-react'
import { useCallback, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router'
import { useAuth } from '../features/auth/authContext'
import { IDLE_SIGNED_OUT_KEY, useIdleSignOut } from '../features/auth/useIdleSignOut'
import { supabase } from '../lib/supabase'
import { BrandMark } from './layout/BrandMark'
import { Button, buttonClasses, cx, Dialog, ErrorBoundary, Icon } from './ui'

type Item = { to: string; label: string; short?: string; icon: LucideIcon; end?: boolean; mobile: boolean }

// Sidebar on desktop; on phones the first four sit in the tab bar and the rest under "More" (FSD §1).
const NAV: Item[] = [
  { to: '/', label: 'Dashboard', short: 'Home', icon: LayoutDashboard, end: true, mobile: true },
  { to: '/meetings', label: 'Meetings', icon: FileText, mobile: true },
  { to: '/tasks', label: 'Tasks', icon: ListChecks, mobile: true },
  { to: '/ask', label: 'Ask', icon: MessageCircleQuestionMark, mobile: true },
  { to: '/templates', label: 'Templates', icon: LayoutTemplate, mobile: false },
  { to: '/workspaces', label: 'Workspaces', icon: Users, mobile: false },
]
const MORE: { to: string; label: string; icon: LucideIcon }[] = [
  { to: '/templates', label: 'Templates', icon: LayoutTemplate },
  { to: '/workspaces', label: 'Workspaces', icon: Users },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/pricing', label: 'Plans and pricing', icon: Tag },
]

const itemBase =
  'flex items-center rounded-md font-medium transition-colors duration-(--mw-duration-fade) aria-[current=page]:text-text'

export function AppShell() {
  const { session, signOut } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [moreOpen, setMoreOpen] = useState(false)
  const email = session?.user.email

  const handleIdle = useCallback(() => {
    try {
      sessionStorage.setItem(IDLE_SIGNED_OUT_KEY, '1')
    } catch {
      /* storage unavailable */
    }
    void supabase.auth.signOut({ scope: 'local' }).then(() => navigate('/login', { replace: true }))
  }, [navigate])
  useIdleSignOut(Boolean(session), handleIdle)

  async function handleSignOut() {
    await signOut()
    navigate('/login', { replace: true })
  }
  const moreActive = MORE.some((m) => location.pathname.startsWith(m.to))

  return (
    <div className="min-h-dvh md:grid md:grid-cols-[15rem_minmax(0,1fr)]">
      <a
        href="#main"
        className="sr-only z-(--mw-z-toast) rounded-md bg-surface px-4 py-3 shadow-2 focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        Skip to content
      </a>

      {/* Phone top bar */}
      <header className="sticky top-0 z-(--mw-z-nav) flex min-h-14 items-center justify-between border-b border-border bg-canvas/85 px-4 backdrop-blur-md md:hidden">
        <BrandMark />
        <Link to="/meetings/new" aria-label="New meeting" className={buttonClasses('primary', 'md', 'w-11 px-0')}>
          <Icon as={Plus} />
        </Link>
      </header>

      <nav
        aria-label="Main"
        className={cx(
          // phone: bottom tab bar
          'fixed inset-x-0 bottom-0 z-(--mw-z-nav) grid grid-cols-5 border-t border-border bg-surface/90 px-1 pb-[env(safe-area-inset-bottom)] backdrop-blur-md',
          // desktop: sidebar
          'md:sticky md:top-0 md:flex md:h-dvh md:flex-col md:gap-1 md:border-t-0 md:border-r md:bg-canvas md:px-3 md:py-5 md:backdrop-blur-none',
        )}
      >
        <div className="hidden px-2 pb-4 md:block">
          <BrandMark />
        </div>
        <div className="mb-4 hidden md:block">
          <Button icon={Plus} className="w-full" onClick={() => navigate('/meetings/new')}>
            New meeting
          </Button>
        </div>
        {NAV.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={cx(
              itemBase,
              !item.mobile && 'hidden md:flex',
              'min-h-14 flex-col justify-center gap-0.5 px-0.5 text-caption tracking-normal text-muted aria-[current=page]:text-accent',
              'md:min-h-11 md:flex-row md:justify-start md:gap-3 md:px-3 md:text-small md:hover:bg-sunken md:aria-[current=page]:bg-surface md:aria-[current=page]:text-text md:aria-[current=page]:shadow-1',
            )}
          >
            <Icon as={item.icon} />
            {item.short ? (
              <>
                <span className="max-w-full truncate md:hidden">{item.short}</span>
                <span className="hidden md:inline">{item.label}</span>
              </>
            ) : (
              <span className="max-w-full truncate">{item.label}</span>
            )}
          </NavLink>
        ))}
        <button
          type="button"
          onClick={() => setMoreOpen(true)}
          aria-haspopup="dialog"
          className={cx(
            itemBase,
            'min-h-14 flex-col justify-center gap-0.5 px-1 text-caption md:hidden',
            moreActive ? 'text-accent' : 'text-muted',
          )}
        >
          <Icon as={MenuIcon} />
          More
        </button>

        <div className="hidden flex-1 md:block" />
        <NavLink
          to="/settings"
          className={cx(
            itemBase,
            'hidden min-h-11 gap-3 px-3 text-small text-muted hover:bg-sunken md:flex md:aria-[current=page]:bg-surface md:aria-[current=page]:shadow-1',
          )}
        >
          <Icon as={Settings} />
          Settings
        </NavLink>
        <div className="mt-2 hidden border-t border-border pt-3 md:block">
          <p className="flex min-h-9 items-center gap-2 px-3 text-caption text-muted" title={email}>
            <Icon as={UserRound} size="sm" />
            <span className="truncate">{email}</span>
          </p>
          <Button variant="ghost" icon={LogOut} className="w-full justify-start" onClick={handleSignOut}>
            Sign out
          </Button>
        </div>
      </nav>

      <main id="main" className="min-w-0 px-4 pt-6 pb-28 sm:px-6 md:px-10 md:pt-10 md:pb-16">
        <ErrorBoundary inline key={location.pathname}>
          <Outlet />
        </ErrorBoundary>
      </main>

      {moreOpen && (
        <Dialog variant="sheet" title="More" onClose={() => setMoreOpen(false)}>
          <ul className="-mx-2">
            {MORE.map((m) => (
              <li key={m.to}>
                <Link
                  to={m.to}
                  onClick={() => setMoreOpen(false)}
                  className="flex min-h-12 items-center gap-3 rounded-md px-2 text-body font-medium text-text hover:bg-sunken"
                >
                  <Icon as={m.icon} className="text-muted" />
                  {m.label}
                </Link>
              </li>
            ))}
          </ul>
          <div className="mt-4 border-t border-border pt-4">
            <p className="flex items-center gap-2 text-small text-muted">
              <Icon as={UserRound} size="sm" />
              <span className="truncate">{email}</span>
            </p>
            <Button variant="secondary" icon={LogOut} className="mt-3 w-full" onClick={handleSignOut}>
              Sign out
            </Button>
          </div>
        </Dialog>
      )}
    </div>
  )
}
