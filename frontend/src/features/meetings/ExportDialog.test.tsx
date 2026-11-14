import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { meetingFixture, transcriptFixture } from '../../test/fixtures'
import { renderApp } from '../../test/render'
import { fakeSession, setSession } from '../../test/supabaseMock'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})

const api = vi.hoisted(() => ({
  getMeeting: vi.fn(),
  getMeetingStatus: vi.fn(),
  getTranscript: vi.fn(),
  exportMeeting: vi.fn(),
  exportChatText: vi.fn(),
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
})

test('export preview: PDF download, chat copy and the unconfirmed option (S-09)', async () => {
  api.exportMeeting.mockResolvedValue({ blob: new Blob(['%PDF-']), filename: 'meeting-notes-2026-11-14-x.pdf' })
  api.exportChatText.mockResolvedValue('*Notes*')
  URL.createObjectURL = vi.fn(() => 'blob:x')
  URL.revokeObjectURL = vi.fn()
  const user = userEvent.setup()
  const writeText = vi.fn().mockResolvedValue(undefined)
  Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })
  renderApp(<App />, '/meetings/m1')
  await user.click(await screen.findByRole('button', { name: /Export/ }))
  const dialog = screen.getByRole('dialog', { name: 'Export notes' })
  const preview = within(dialog).getByRole('region', { name: 'Export preview' })
  expect(within(preview).getByText('Update the project slides')).toBeInTheDocument()

  await user.click(within(dialog).getByRole('button', { name: /Download PDF/ }))
  expect(api.exportMeeting).toHaveBeenCalledWith('m1', 'pdf', true)

  await user.click(within(dialog).getByRole('checkbox', { name: /Include unconfirmed items/ }))
  expect(within(preview).queryByText('Update the project slides')).not.toBeInTheDocument()
  await user.click(within(dialog).getByRole('button', { name: /Copy for chat/ }))
  expect(api.exportChatText).toHaveBeenCalledWith('m1', false)
  await waitFor(() => expect(writeText).toHaveBeenCalledWith('*Notes*'))
  expect(within(dialog).getByRole('status')).toHaveTextContent('Chat text copied to the clipboard')

  await user.keyboard('{Escape}')
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})
