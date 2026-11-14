import { useQuery } from '@tanstack/react-query'
import { useCallback } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router'
import { getHealth } from '../lib/api'
import { DEMO_MODE } from '../lib/messages'
import { useAuth } from '../features/auth/authContext'
import { IDLE_SIGNED_OUT_KEY, useIdleSignOut } from '../features/auth/useIdleSignOut'
import { supabase } from '../lib/supabase'
import { Button } from './ui'

const nav = [
  { to: '/', label: 'Dashboard', icon: '▦', end: true },
  { to: '/meetings', label: 'Meetings', icon: '☰', end: false },
  { to: '/tasks', label: 'My Tasks', icon: '✓', end: false },
  { to: '/ask', label: 'Ask', icon: '?', end: false },
  { to: '/workspaces', label: 'Workspaces', icon: '◇', end: false },
  { to: '/settings', label: 'Settings', icon: '⚙', end: false },
]

export function AppShell() {
  const { session, signOut } = useAuth()
  const navigate = useNavigate()
  const health = useQuery({ queryKey: ['health'], queryFn: getHealth, staleTime: 5 * 60_000 })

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

  return (
    <div className="min-h-screen md:flex">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:rounded focus:bg-white focus:p-2"
      >
        Skip to content
      </a>
      {/* Sidebar on desktop, bottom bar under 768 px (FSD §1). */}
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-10 flex border-t border-slate-200 bg-white md:static md:w-56 md:flex-col md:border-r md:border-t-0 md:p-4"
      >
        <Link to="/" className="hidden px-2 pb-6 text-lg font-semibold text-indigo-700 md:block">
          MeetWise
        </Link>
        {nav.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            className={({ isActive }) =>
              `flex flex-1 flex-col items-center gap-1 px-3 py-2 text-xs md:flex-none md:flex-row md:rounded-md md:text-sm ${
                isActive ? 'font-semibold text-indigo-700 md:bg-indigo-50' : 'text-slate-700 hover:bg-slate-100'
              }`
            }
          >
            <span aria-hidden="true">{item.icon}</span>
            {item.label}
          </NavLink>
        ))}
      </nav>
      <div className="flex min-w-0 flex-1 flex-col pb-16 md:pb-0">
        <header className="flex items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3">
          <span className="font-semibold text-indigo-700 md:hidden">MeetWise</span>
          <div className="ml-auto flex items-center gap-2">
            <Button onClick={() => navigate('/meetings/new')}>
              <span aria-hidden="true">＋</span> New meeting
            </Button>
            <span className="hidden max-w-48 truncate text-sm text-slate-600 sm:inline" title={session?.user.email}>
              {session?.user.email}
            </span>
            <Button variant="ghost" onClick={handleSignOut}>
              Sign out
            </Button>
          </div>
        </header>
        {health.data?.mode === 'demo' && (
          <p role="note" className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-900">
            <span aria-hidden="true">ℹ </span>
            {DEMO_MODE}
          </p>
        )}
        <main id="main" className="mx-auto w-full max-w-5xl flex-1 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
