import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import type { MeetingTemplate } from '../../lib/types'
import { renderApp } from '../../test/render'
import { fakeSession, setSession } from '../../test/supabaseMock'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})
const api = vi.hoisted(() => ({
  listTemplates: vi.fn(),
  createTemplate: vi.fn(),
  updateTemplate: vi.fn(),
  deleteTemplate: vi.fn(),
}))
vi.mock('../../lib/api', async (orig) => ({ ...(await orig<typeof import('../../lib/api')>()), ...api }))

const builtin: MeetingTemplate = {
  id: 'builtin:general',
  slug: 'general',
  name: 'General meeting',
  description: 'Balanced summary.',
  instructions: 'Provide a balanced overview.',
  is_builtin: true,
  meeting_count: 3,
}
const custom: MeetingTemplate = {
  ...builtin,
  id: 't1',
  slug: 'architecture_review',
  name: 'Architecture review',
  description: 'Design reviews',
  instructions: 'Group key points under Problem, Proposal and Risks.',
  is_builtin: false,
  meeting_count: 1,
}

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.listTemplates.mockResolvedValue({ items: [builtin, custom] })
})

test('lists built-in and custom templates; only custom ones can be edited or deleted', async () => {
  renderApp(<App />, '/templates')
  expect(await screen.findByRole('heading', { name: 'Meeting templates' })).toBeInTheDocument()
  expect(await screen.findByRole('heading', { name: 'Architecture review' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Edit Architecture review' })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Edit General meeting' })).not.toBeInTheDocument()
  expect(screen.getByRole('link', { name: '3 meetings' })).toHaveAttribute('href', '/meetings?template=general')
})

test('creating a template checks the instructions, then saves', async () => {
  api.createTemplate.mockResolvedValue({ ...custom, id: 't2', name: 'Postmortem' })
  const user = userEvent.setup()
  renderApp(<App />, '/templates')
  await user.click(await screen.findByRole('button', { name: 'New template' }))
  const dialog = await screen.findByRole('dialog', { name: 'New meeting template' })
  await user.type(within(dialog).getByLabelText(/Template name/), 'Postmortem')
  await user.type(within(dialog).getByLabelText(/AI extraction focus instructions/), 'short')
  await user.click(within(dialog).getByRole('button', { name: 'Create template' }))
  expect(await within(dialog).findByText('Enter at least 10 characters of extraction instructions.')).toBeInTheDocument()
  expect(api.createTemplate).not.toHaveBeenCalled()

  await user.type(within(dialog).getByLabelText(/AI extraction focus instructions/), ' root cause and MTTR')
  await user.click(within(dialog).getByRole('button', { name: 'Create template' }))
  await waitFor(() =>
    expect(api.createTemplate).toHaveBeenCalledWith({
      name: 'Postmortem',
      description: '',
      instructions: 'short root cause and MTTR',
    }),
  )
})

test('deleting asks for confirmation first', async () => {
  api.deleteTemplate.mockResolvedValue(undefined)
  const user = userEvent.setup()
  renderApp(<App />, '/templates')
  await user.click(await screen.findByRole('button', { name: 'Delete Architecture review' }))
  const confirm = await screen.findByRole('alertdialog', { name: 'Delete “Architecture review”?' })
  expect(api.deleteTemplate).not.toHaveBeenCalled()
  await user.click(within(confirm).getByRole('button', { name: 'Delete template' }))
  await waitFor(() => expect(api.deleteTemplate).toHaveBeenCalledWith('t1'))
})
