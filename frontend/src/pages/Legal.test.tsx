import { screen, within } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../App'
import { renderApp } from '../test/render'
import { setSession } from '../test/supabaseMock'

vi.mock('../lib/supabase', async () => {
  const { authMock } = await import('../test/supabaseMock')
  return { supabase: { auth: authMock } }
})
const api = vi.hoisted(() => ({ getHealth: vi.fn() }))
vi.mock('../lib/api', async (orig) => ({ ...(await orig<typeof import('../lib/api')>()), ...api }))

beforeEach(() => {
  setSession(null)
  api.getHealth.mockResolvedValue({ status: 'ok', version: 't', llm_tier: 'paid' })
})

test('privacy notice covers the DPDP duties and links to the terms (PRV-04)', async () => {
  renderApp(<App />, '/privacy')
  expect(await screen.findByRole('heading', { name: 'Privacy Notice', level: 1 })).toBeInTheDocument()
  for (const h of ['What we collect', 'Why', 'Who processes it', 'How long we keep it', 'Your rights', 'Grievance contact']) {
    expect(screen.getByRole('heading', { name: h })).toBeInTheDocument()
  }
  expect(screen.getByText(/will be published here before launch/)).toBeInTheDocument()
  const article = screen.getByRole('article')
  expect(within(article).getByRole('link', { name: 'Terms of use' })).toHaveAttribute('href', '/terms')
})

test('terms of use page', async () => {
  renderApp(<App />, '/terms')
  expect(await screen.findByRole('heading', { name: 'Terms of use' })).toBeInTheDocument()
  expect(screen.getByText(/participants know they are being recorded/)).toBeInTheDocument()
})
