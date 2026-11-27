import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import { MIC_DENIED, Recorder } from './Recorder'

class FakeRecorder {
  static isTypeSupported = (t: string) => t === 'audio/webm;codecs=opus'
  mimeType = 'audio/webm;codecs=opus'
  ondataavailable: ((e: { data: Blob }) => void) | null = null
  onstop: (() => void) | null = null
  constructor(public stream: { getTracks: () => { stop: () => void }[] }) {}
  start() {}
  stop() {
    this.ondataavailable?.({ data: new Blob(['abc'], { type: 'audio/webm' }) })
    this.onstop?.()
  }
}

afterEach(() => vi.unstubAllGlobals())

test('records in the browser and hands over a webm file (ING-08)', async () => {
  const stop = vi.fn()
  vi.stubGlobal('MediaRecorder', FakeRecorder)
  Object.defineProperty(navigator, 'mediaDevices', {
    value: { getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [{ stop }] }) },
    configurable: true,
  })
  const onRecorded = vi.fn()
  const user = userEvent.setup()
  render(<Recorder onRecorded={onRecorded} />)
  await user.click(screen.getByRole('button', { name: /Record in the browser/ }))
  expect(await screen.findByRole('status')).toHaveTextContent('Recording 00:00')
  await user.click(screen.getByRole('button', { name: 'Stop recording' }))
  const file = onRecorded.mock.calls[0]![0] as File
  expect(file.name).toMatch(/^recording-\d{12}\.webm$/)
  expect(file.type).toBe('audio/webm')
  expect(stop).toHaveBeenCalled() // the microphone is released
})

test('a denied microphone shows a clear message', async () => {
  vi.stubGlobal('MediaRecorder', FakeRecorder)
  Object.defineProperty(navigator, 'mediaDevices', {
    value: { getUserMedia: vi.fn().mockRejectedValue(new Error('NotAllowedError')) },
    configurable: true,
  })
  const user = userEvent.setup()
  render(<Recorder onRecorded={vi.fn()} />)
  await user.click(screen.getByRole('button', { name: /Record in the browser/ }))
  expect(await screen.findByRole('alert')).toHaveTextContent(MIC_DENIED)
})
