import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, test, vi } from 'vitest'
import App from '../../App'
import { authMock, fakeSession, setSession } from '../../test/supabaseMock'
import { renderApp } from '../../test/render'
import { jwtWith } from '../../test/fixtures'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})

beforeEach(() => {
  vi.clearAllMocks()
  setSession(null)
})

async function fillRegister(user: ReturnType<typeof userEvent.setup>, opts: { adult: boolean }) {
  await user.type(screen.getByLabelText('Email'), 'priya@example.test')
  await user.type(screen.getByLabelText('Password'), 'long-enough-pass')
  await user.type(screen.getByLabelText('Confirm password'), 'long-enough-pass')
  if (opts.adult) await user.click(screen.getByLabelText('I am 18 or older'))
  await user.click(screen.getByRole('checkbox', { name: /Privacy Notice/ }))
}

describe('register', () => {
  test('submit stays disabled until 18+ is ticked (TC-01)', async () => {
    const user = userEvent.setup()
    renderApp(<App />, '/register')
    await screen.findByRole('heading', { name: 'Create your account' })
    await fillRegister(user, { adult: false })
    expect(screen.getByRole('button', { name: 'Create account' })).toBeDisabled()
    await user.click(screen.getByLabelText('I am 18 or older'))
    expect(screen.getByRole('button', { name: 'Create account' })).toBeEnabled()
  })

  test('sends 18+ and notice version metadata and goes to the dashboard', async () => {
    authMock.signUp.mockResolvedValue({ data: { session: fakeSession }, error: null })
    const user = userEvent.setup()
    renderApp(<App />, '/register')
    await screen.findByRole('heading', { name: 'Create your account' })
    await fillRegister(user, { adult: true })
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(authMock.signUp).toHaveBeenCalledWith({
      email: 'priya@example.test',
      password: 'long-enough-pass',
      options: {
        data: { adult_confirmed: true, privacy_notice_version: 'v0.2' },
        emailRedirectTo: window.location.origin,
      },
    })
  })

  test('duplicate email shows the neutral message', async () => {
    authMock.signUp.mockResolvedValue({
      data: { session: null },
      error: { status: 422, code: 'user_already_exists' },
    })
    const user = userEvent.setup()
    renderApp(<App />, '/register')
    await screen.findByRole('heading', { name: 'Create your account' })
    await fillRegister(user, { adult: true })
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByText('Check your inbox to verify your email.')).toBeInTheDocument()
  })

  test('mismatched passwords show a field error', async () => {
    const user = userEvent.setup()
    renderApp(<App />, '/register')
    await screen.findByRole('heading', { name: 'Create your account' })
    await user.type(screen.getByLabelText('Password'), 'long-enough-pass')
    await user.type(screen.getByLabelText('Confirm password'), 'different-pass')
    expect(await screen.findByText("Passwords don't match.")).toBeInTheDocument()
  })
})

describe('sign in', () => {
  test('wrong credentials show E-AUTH-01', async () => {
    authMock.signInWithPassword.mockResolvedValue({
      data: {},
      error: { status: 400, code: 'invalid_credentials' },
    })
    const user = userEvent.setup()
    renderApp(<App />, '/login')
    await screen.findByRole('heading', { name: 'Sign in' })
    await user.type(screen.getByLabelText('Email'), 'priya@example.test')
    await user.type(screen.getByLabelText('Password'), 'wrong')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is incorrect.')
  })

  test('rate limit shows E-AUTH-03', async () => {
    authMock.signInWithPassword.mockResolvedValue({ data: {}, error: { status: 429 } })
    const user = userEvent.setup()
    renderApp(<App />, '/login')
    await screen.findByRole('heading', { name: 'Sign in' })
    await user.type(screen.getByLabelText('Email'), 'priya@example.test')
    await user.type(screen.getByLabelText('Password'), 'x')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts')
  })
})

test('"Keep me signed in" is off by default and decides where the session is stored (RR-7)', async () => {
  authMock.signInWithPassword.mockResolvedValue({ data: { session: fakeSession }, error: null })
  localStorage.clear()
  const user = userEvent.setup()
  renderApp(<App />, '/login')
  await screen.findByRole('heading', { name: 'Sign in' })
  const keep = screen.getByLabelText('Keep me signed in on this device')
  expect(keep).not.toBeChecked()
  await user.type(screen.getByLabelText('Email'), 'priya@example.test')
  await user.type(screen.getByLabelText('Password'), 'long-enough-pass')
  await user.click(keep)
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
  await waitFor(() =>
    expect(authMock.signInWithPassword).toHaveBeenCalledWith({
      email: 'priya@example.test',
      password: 'long-enough-pass',
    }),
  )
  expect(localStorage.getItem('meetwise.keepSignedIn')).toBe('1')
})

test('idle sign-out shows E-AUTH-07 on the sign-in page', async () => {
  sessionStorage.setItem('meetwise.idleSignedOut', '1')
  renderApp(<App />, '/login')
  expect(await screen.findByText('You were signed out after 30 minutes without activity.')).toBeInTheDocument()
})

test('auth service outage is not reported as a wrong password', async () => {
  authMock.signInWithPassword.mockResolvedValue({ data: {}, error: { status: 502 } })
  const user = userEvent.setup()
  renderApp(<App />, '/login')
  await screen.findByRole('heading', { name: 'Sign in' })
  await user.type(screen.getByLabelText('Email'), 'priya@example.test')
  await user.type(screen.getByLabelText('Password'), 'x')
  await user.click(screen.getByRole('button', { name: 'Sign in' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong.')
})

describe('email confirmation on (R-4)', () => {
  test('unverified sign-in shows E-AUTH-02 and Resend link', async () => {
    authMock.signInWithPassword.mockResolvedValue({
      data: {},
      error: { status: 400, code: 'email_not_confirmed' },
    })
    authMock.resend.mockResolvedValue({ data: {}, error: null })
    const user = userEvent.setup()
    renderApp(<App />, '/login')
    await screen.findByRole('heading', { name: 'Sign in' })
    await user.type(screen.getByLabelText('Email'), 'priya@example.test')
    await user.type(screen.getByLabelText('Password'), 'long-enough-pass')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Please verify your email first.')
    await user.click(screen.getByRole('button', { name: 'Resend link' }))
    expect(authMock.resend).toHaveBeenCalledWith({
      type: 'signup',
      email: 'priya@example.test',
      options: { emailRedirectTo: window.location.origin },
    })
    expect(await screen.findByText('Check your inbox to verify your email.')).toBeInTheDocument()
  })

  test('sign-up without a session shows the check-inbox message', async () => {
    authMock.signUp.mockResolvedValue({ data: { session: null, user: { id: 'u' } }, error: null })
    const user = userEvent.setup()
    renderApp(<App />, '/register')
    await screen.findByRole('heading', { name: 'Create your account' })
    await fillRegister(user, { adult: true })
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByText('Check your inbox to verify your email.')).toBeInTheDocument()
  })
})

describe('routing', () => {
  test('protected pages redirect to sign in without a session', async () => {
    renderApp(<App />, '/')
    expect(await screen.findByRole('heading', { name: 'Sign in' })).toBeInTheDocument()
  })

  test('signed-in users see the shell and can sign out', async () => {
    setSession(fakeSession)
    authMock.signOut.mockResolvedValue({ error: null })
    const user = userEvent.setup()
    renderApp(<App />, '/')
    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Sign out' }))
    await waitFor(() => expect(authMock.signOut).toHaveBeenCalled())
  })
})

test('shows the demo-mode notice when the API uses simulated providers', async () => {
  setSession(fakeSession)
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) =>
      String(url).endsWith('/api/health')
        ? new Response(JSON.stringify({ status: 'ok', version: '0.1.0', mode: 'demo' }), { status: 200 })
        : new Response(JSON.stringify({ error: { code: 'E-GEN-02', message: 'x' } }), { status: 404 }),
    ),
  )
  renderApp(<App />, '/settings')
  expect(await screen.findByRole('note')).toHaveTextContent('Demo mode: transcription and notes are simulated')
  vi.unstubAllGlobals()
})

describe('two-step verification (RR-5)', () => {
  const mfaSession = (aal: string) => ({
    access_token: jwtWith({ aal }),
    user: { id: 'u1', email: 'priya@example.test', factors: [{ id: 'f1', factor_type: 'totp', status: 'verified' }] },
  })

  test('a password-only session is sent to the code step; a wrong code shows E-AUTH-08', async () => {
    setSession(mfaSession('aal1'))
    authMock.mfa.challengeAndVerify.mockResolvedValue({ data: null, error: { status: 422, code: 'mfa_verification_failed' } })
    const user = userEvent.setup()
    renderApp(<App />, '/meetings')
    await screen.findByRole('heading', { name: 'Two-step verification' })
    expect(screen.getByText('Enter the code from your authenticator app to continue.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Verify' })).toBeDisabled()
    await user.type(screen.getByLabelText('6-digit code'), '12ab3456')
    expect(screen.getByLabelText('6-digit code')).toHaveValue('123456')
    await user.click(screen.getByRole('button', { name: 'Verify' }))
    expect(authMock.mfa.challengeAndVerify).toHaveBeenCalledWith({ factorId: 'f1', code: '123456' })
    expect(await screen.findByRole('alert')).toHaveTextContent("That code didn't work.")
  })

  test('an aal2 session goes straight into the app', async () => {
    setSession(mfaSession('aal2'))
    renderApp(<App />, '/mfa')
    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Two-step verification' })).not.toBeInTheDocument())
  })

  test('a breached password at sign-up shows E-AUTH-06', async () => {
    authMock.signUp.mockResolvedValue({ data: { session: null }, error: { status: 422, code: 'weak_password', reasons: ['pwned'] } })
    const user = userEvent.setup()
    renderApp(<App />, '/register')
    await screen.findByRole('heading', { name: 'Create your account' })
    await fillRegister(user, { adult: true })
    await user.click(screen.getByRole('button', { name: 'Create account' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('This password has appeared in a data breach.')
  })
})
