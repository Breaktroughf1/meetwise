import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { meetingFixture, transcriptFixture } from '../../test/fixtures'
import { renderApp } from '../../test/render'
import { fakeSession, setSession } from '../../test/supabaseMock'
import { isOverdue } from './ActionItemsSection'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})

const api = vi.hoisted(() => ({
  getMeeting: vi.fn(),
  getMeetingStatus: vi.fn(),
  getTranscript: vi.fn(),
  updateActionItem: vi.fn(),
  createActionItem: vi.fn(),
  deleteActionItem: vi.fn(),
  confirmDecision: vi.fn(),
}))
vi.mock('../../lib/api', async (orig) => ({
  ...(await orig<typeof import('../../lib/api')>()),
  ...api,
}))

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.getMeeting.mockResolvedValue(meetingFixture())
  api.getTranscript.mockResolvedValue(transcriptFixture)
  api.updateActionItem.mockResolvedValue({})
})

async function openPage() {
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await screen.findByRole('heading', { name: 'Action items' })
  return user
}

test('confirm one task', async () => {
  const user = await openPage()
  await user.click(screen.getByRole('button', { name: 'Confirm: Write the API spec' }))
  expect(api.updateActionItem).toHaveBeenCalledWith('m1', 'a1', { confirmed: true })
})

test('confirm all unconfirmed tasks', async () => {
  const user = await openPage()
  await user.click(screen.getByRole('button', { name: /Confirm all \(2\)/ }))
  await waitFor(() => expect(api.updateActionItem).toHaveBeenCalledTimes(2))
})

test('edit drawer saves owner, date and status like the demo', async () => {
  const user = await openPage()
  await user.click(screen.getByRole('button', { name: 'Edit: Update the project slides' }))
  const dialog = screen.getByRole('dialog', { name: 'Edit action item' })
  await user.type(within(dialog).getByLabelText('Owner'), 'Anita')
  await user.type(within(dialog).getByLabelText('Due date'), '2026-11-16')
  await user.click(within(dialog).getByLabelText('In progress'))
  await user.click(within(dialog).getByRole('button', { name: 'Save' }))
  await waitFor(() =>
    expect(api.updateActionItem).toHaveBeenCalledWith('m1', 'a2', {
      task_text: 'Update the project slides',
      owner: 'Anita',
      due_date: '2026-11-16',
      status: 'in_progress',
    }),
  )
})

test('drawer closes on Escape and shows original wording', async () => {
  const user = await openPage()
  await user.click(screen.getByRole('button', { name: 'Edit: Write the API spec' }))
  expect(screen.getByText('“by Friday”')).toBeInTheDocument()
  await user.keyboard('{Escape}')
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})

test('delete asks for confirmation', async () => {
  api.deleteActionItem.mockResolvedValue(undefined)
  const user = await openPage()
  await user.click(screen.getByRole('button', { name: 'Edit: Write the API spec' }))
  const dialog = screen.getByRole('dialog', { name: 'Edit action item' })
  await user.click(within(dialog).getByRole('button', { name: 'Delete' }))
  expect(api.deleteActionItem).not.toHaveBeenCalled()
  await user.click(within(dialog).getByRole('button', { name: 'Confirm delete' }))
  await waitFor(() => expect(api.deleteActionItem).toHaveBeenCalledWith('m1', 'a1'))
})

test('confirm a decision', async () => {
  api.confirmDecision.mockResolvedValue({})
  const user = await openPage()
  await user.click(screen.getByRole('button', { name: 'Confirm decision: Use Supabase.' }))
  expect(api.confirmDecision).toHaveBeenCalledWith('m1', 'd1')
})

test('overdue rule (BR-15, TC-26)', () => {
  const base = meetingFixture().action_items[0]!
  expect(isOverdue({ ...base, due_date: '2026-11-08' }, '2026-11-09')).toBe(true)
  expect(isOverdue({ ...base, due_date: '2026-11-09' }, '2026-11-09')).toBe(false)
  expect(isOverdue({ ...base, due_date: '2026-11-08', status: 'completed' }, '2026-11-09')).toBe(false)
  expect(isOverdue({ ...base, due_date: null }, '2026-11-09')).toBe(false)
})
