import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, test, vi } from 'vitest'
import App from '../../App'
import { renderApp } from '../../test/render'
import { fakeSession, setSession } from '../../test/supabaseMock'

vi.mock('../../lib/supabase', async () => {
  const { authMock } = await import('../../test/supabaseMock')
  return { supabase: { auth: authMock } }
})

const createMeeting = vi.fn()
const getHealth = vi.fn()
vi.mock('../../lib/api', async (orig) => {
  const actual = await orig<typeof import('../../lib/api')>()
  return {
    ...actual,
    createMeeting: (...args: unknown[]) => createMeeting(...args),
    getHealth: () => getHealth(),
  }
})

vi.mock('./fileChecks', async (orig) => ({
  ...(await orig<typeof import('./fileChecks')>()),
  readAudioDuration: () => Promise.resolve(60), // jsdom cannot decode audio
  readVideoDuration: () => Promise.resolve(60),
}))

beforeEach(() => {
  vi.clearAllMocks()
  setSession(fakeSession)
  getHealth.mockResolvedValue({ status: 'ok', version: 't', mode: 'live', llm_tier: 'paid' })
})

async function open(opts: Parameters<typeof userEvent.setup>[0] = {}) {
  renderApp(<App />, '/meetings/new')
  await screen.findByRole('heading', { name: 'New meeting' })
  return userEvent.setup(opts)
}

test('shows the provider notice and demo limits', async () => {
  await open()
  expect(screen.getByText(/transcribed by AssemblyAI and analysed by Google Gemini/)).toBeInTheDocument()
  expect(screen.getByText('MP3, WAV, M4A up to 50 MB and 60 minutes')).toBeInTheDocument()
})

test('free Gemini tier shows the free-tier notice instead (AI-03)', async () => {
  getHealth.mockResolvedValue({ status: 'ok', version: 't', mode: 'live', llm_tier: 'free' })
  await open()
  expect(await screen.findByText(/on its free tier: Google may use this content/)).toBeInTheDocument()
  expect(screen.queryByText(/your content is not used to train/)).not.toBeInTheDocument()
})

test('rejects an unsupported audio file type on the client', async () => {
  const user = await open({ applyAccept: false })
  const input = document.querySelector('input[type=file]') as HTMLInputElement
  await user.upload(input, new File(['x'], 'notes.pdf', { type: 'application/pdf' }))
  expect(await screen.findByRole('alert')).toHaveTextContent("This file type isn't supported.")
})

test('rejects a file over the size limit', async () => {
  const user = await open()
  const big = new File(['x'], 'talk.mp3', { type: 'audio/mpeg' })
  Object.defineProperty(big, 'size', { value: 51 * 1024 * 1024 })
  await user.upload(document.querySelector('input[type=file]') as HTMLInputElement, big)
  expect(await screen.findByRole('alert')).toHaveTextContent('This file is larger than 50 MB.')
})

test('paste flow needs consent, then uploads and opens the meeting (TC-09)', async () => {
  createMeeting.mockResolvedValue({ id: 'm1', status: 'uploaded' })
  const user = await open()
  await user.type(screen.getByLabelText('Title'), 'Capstone sprint planning')
  await user.click(screen.getByRole('radio', { name: 'Paste text' }))
  await user.type(screen.getByLabelText('Transcript text'), 'Priya: hello')
  const submit = screen.getByRole('button', { name: 'Upload and process' })
  expect(submit).toBeDisabled()
  await user.click(screen.getByLabelText(/Everyone in this recording knows/))
  expect(submit).toBeEnabled()
  await user.click(submit)
  await waitFor(() => expect(createMeeting).toHaveBeenCalled())
  expect(createMeeting.mock.calls[0]![0]).toMatchObject({
    title: 'Capstone sprint planning',
    sourceType: 'pasted_text',
    consent: true,
    text: 'Priya: hello',
  })
})

test('audio: names and terms are optional, validated and sent (STT-05)', async () => {
  createMeeting.mockResolvedValue({ id: 'm2', status: 'uploaded' })
  const user = await open()
  await user.type(screen.getByLabelText('Title'), 'Sprint planning')
  await user.upload(
    document.querySelector('input[type=file]') as HTMLInputElement,
    new File(['ID3'], 'demo.mp3', { type: 'audio/mpeg' }),
  )
  await user.click(screen.getByLabelText(/Everyone in this recording knows/))
  const terms = screen.getByLabelText('Names and terms (optional)')
  const submit = screen.getByRole('button', { name: 'Upload and process' })
  await user.type(terms, 'one two three four five six seven')
  expect(await screen.findByText(/Use up to 50 names or terms/)).toBeInTheDocument()
  expect(submit).toBeDisabled()
  await user.clear(terms)
  await user.type(terms, 'Supabase, FastAPI{Enter}Anita Menon')
  await waitFor(() => expect(submit).toBeEnabled())
  await user.click(submit)
  await waitFor(() => expect(createMeeting).toHaveBeenCalled())
  expect(createMeeting.mock.calls[0]![0]).toMatchObject({
    sourceType: 'audio',
    terms: ['Supabase', 'FastAPI', 'Anita Menon'],
  })
})

test('names and terms are only offered for audio', async () => {
  const user = await open()
  expect(screen.getByLabelText('Names and terms (optional)')).toBeInTheDocument()
  await user.click(screen.getByRole('radio', { name: 'Paste text' }))
  expect(screen.queryByLabelText('Names and terms (optional)')).not.toBeInTheDocument()
})

test('shows the server error message', async () => {
  const { ApiError } = await import('../../lib/api')
  createMeeting.mockRejectedValue(new ApiError(400, 'E-UPL-04', "We couldn't read this file. It may be damaged."))
  const user = await open()
  await user.type(screen.getByLabelText('Title'), 'T')
  await user.click(screen.getByRole('radio', { name: 'Paste text' }))
  await user.type(screen.getByLabelText('Transcript text'), 'x')
  await user.click(screen.getByLabelText(/Everyone in this recording knows/))
  await user.click(screen.getByRole('button', { name: 'Upload and process' }))
  expect(await screen.findByRole('alert')).toHaveTextContent("We couldn't read this file.")
})

test('transcript tab accepts DOCX, VTT and SRT', async () => {
  const user = await open()
  await user.click(screen.getByRole('radio', { name: 'Transcript file' }))
  expect(screen.getByText('TXT, DOCX, VTT, SRT up to 2 MB')).toBeInTheDocument()
  const input = document.querySelector('input[type=file]') as HTMLInputElement
  await user.upload(input, new File(['WEBVTT'], 'call.vtt', { type: 'text/vtt' }))
  expect(await screen.findByText('Selected: call.vtt')).toBeInTheDocument()
})

test('video tab accepts MP4, WebM, MOV, MKV and submits with sourceType=video', async () => {
  createMeeting.mockResolvedValue({ id: 'm-vid', status: 'uploaded' })
  const user = await open()
  await user.click(screen.getByRole('radio', { name: 'Video file' }))
  expect(screen.getByText('MP4, WebM, MOV, MKV up to 50 MB and 60 minutes')).toBeInTheDocument()
  await user.type(screen.getByLabelText('Title'), 'Video Standup')
  const input = document.querySelector('input[type=file]') as HTMLInputElement
  await user.upload(input, new File(['\x00\x00\x00\x18ftypmp42'], 'standup.mp4', { type: 'video/mp4' }))
  expect(await screen.findByText('Selected: standup.mp4')).toBeInTheDocument()
  await user.click(screen.getByLabelText(/Everyone in this recording knows/))
  await user.click(screen.getByRole('button', { name: 'Upload and process' }))
  await waitFor(() => expect(createMeeting).toHaveBeenCalled())
  expect(createMeeting.mock.calls[0]![0]).toMatchObject({
    title: 'Video Standup',
    sourceType: 'video',
    consent: true,
  })
})
