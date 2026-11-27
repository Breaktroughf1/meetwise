import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { meetingFixture, transcriptFixture } from '../../test/fixtures'
import { renderApp } from '../../test/render'
import { fakeSession, setSession } from '../../test/supabaseMock'
import { topicsFromDraft } from './NotesEditors'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})

const api = vi.hoisted(() => ({
  getMeeting: vi.fn(),
  getMeetingStatus: vi.fn(),
  getTranscript: vi.fn(),
  patchAnalysis: vi.fn(),
  createDecision: vi.fn(),
  editDecision: vi.fn(),
  deleteDecision: vi.fn(),
}))
vi.mock('../../lib/api', async (orig) => ({
  ...(await orig<typeof import('../../lib/api')>()),
  ...api,
}))

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  api.getTranscript.mockResolvedValue(transcriptFixture)
  api.getMeeting.mockResolvedValue(meetingFixture())
})

test('overview autosaves within 2 seconds and shows Edited (REV-02)', async () => {
  const base = meetingFixture().analysis!
  api.patchAnalysis.mockResolvedValue({ ...base, overview: 'Our summary.', edited_sections: ['overview'] })
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('button', { name: 'Edit overview' }))
  const box = screen.getByRole('textbox', { name: 'Overview' })
  await user.clear(box)
  await user.type(box, 'Our summary.')
  await waitFor(() => expect(api.patchAnalysis).toHaveBeenCalledWith('m1', { overview: 'Our summary.' }), {
    timeout: 2000,
  })
  expect(api.patchAnalysis).toHaveBeenCalledTimes(1) // debounced: one save after typing stops
  expect(await screen.findByText('All changes saved')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Done' }))
  expect(await screen.findByText('Edited')).toBeInTheDocument()
  expect(within(screen.getByRole('region', { name: 'Overview' })).getByText('Our summary.')).toBeInTheDocument()
})

test('half-typed topics are not saved; points are capped at 5', () => {
  expect(
    topicsFromDraft([
      { topic: ' Stack ', points: 'FastAPI\n\nReact\n' },
      { topic: 'No points yet', points: '' },
      { topic: '', points: 'orphan' },
      { topic: 'Many', points: '1\n2\n3\n4\n5\n6' },
    ]),
  ).toEqual([
    { topic: 'Stack', points: ['FastAPI', 'React'] },
    { topic: 'Many', points: ['1', '2', '3', '4', '5'] },
  ])
})

test('add, edit and delete decisions', async () => {
  api.createDecision.mockResolvedValue({})
  api.editDecision.mockResolvedValue({})
  api.deleteDecision.mockResolvedValue(undefined)
  const user = userEvent.setup()
  renderApp(<App />, '/meetings/m1')
  const section = await screen.findByRole('region', { name: 'Decisions' })

  await user.type(within(section).getByRole('textbox', { name: 'Add a decision' }), 'Demo on Monday')
  await user.click(within(section).getByRole('button', { name: 'Add' }))
  expect(api.createDecision).toHaveBeenCalledWith('m1', 'Demo on Monday')

  const first = meetingFixture().decisions[0]!
  await user.click(within(section).getByRole('button', { name: `Edit decision: ${first.decision_text}` }))
  const field = within(section).getByRole('textbox', { name: 'Decision' })
  await user.clear(field)
  await user.type(field, 'Use Supabase')
  await user.click(within(section).getByRole('button', { name: 'Save' }))
  expect(api.editDecision).toHaveBeenCalledWith('m1', first.id, 'Use Supabase')

  await user.click(within(section).getByRole('button', { name: `Delete decision: ${first.decision_text}` }))
  await user.click(screen.getByRole('button', { name: 'Delete decision' }))
  expect(api.deleteDecision).toHaveBeenCalledWith('m1', first.id)
})
