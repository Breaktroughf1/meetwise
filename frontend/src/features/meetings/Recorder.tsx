import { useEffect, useRef, useState } from 'react'
import { Alert, Button } from '../../components/ui'
import { LIMITS } from '../../lib/messages'
import { mmss } from '../../lib/dates'

export const MIC_DENIED = "MeetWise can't use your microphone. Allow it in your browser's site settings, or upload a file."
export const RECORDING_HINT = 'Recording stays in this tab until you upload it. Everyone being recorded must know.'

function pickType(): string {
  for (const t of ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4']) {
    if (typeof MediaRecorder !== 'undefined' && MediaRecorder.isTypeSupported?.(t)) return t
  }
  return ''
}

/** ING-08: record audio in the browser (MediaRecorder). Stops automatically at the length limit.
 * The result is handed over as a normal file and goes through the same checks and upload. */
export function Recorder({ onRecorded }: { onRecorded: (file: File) => void }) {
  const [state, setState] = useState<'idle' | 'recording'>('idle')
  const [elapsed, setElapsed] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const recorder = useRef<MediaRecorder | null>(null)
  const timer = useRef<ReturnType<typeof setInterval> | null>(null)
  const supported = typeof window !== 'undefined' && 'MediaRecorder' in window && !!navigator.mediaDevices?.getUserMedia

  useEffect(() => () => {
    if (timer.current) clearInterval(timer.current)
    recorder.current?.stream.getTracks().forEach((t) => t.stop())
  }, [])

  if (!supported) return null

  async function start() {
    setError(null)
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch {
      setError(MIC_DENIED)
      return
    }
    const type = pickType()
    const rec = new MediaRecorder(stream, type ? { mimeType: type } : undefined)
    const chunks: Blob[] = []
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data)
    rec.onstop = () => {
      stream.getTracks().forEach((t) => t.stop())
      if (timer.current) clearInterval(timer.current)
      setState('idle')
      const mime = (rec.mimeType || type || 'audio/webm').split(';')[0]!
      const ext = mime === 'audio/mp4' ? 'm4a' : 'webm'
      const stamp = new Date().toISOString().slice(0, 16).replace(/[-:T]/g, '')
      onRecorded(new File(chunks, `recording-${stamp}.${ext}`, { type: mime }))
    }
    recorder.current = rec
    rec.start(1000)
    setElapsed(0)
    setState('recording')
    const began = Date.now()
    timer.current = setInterval(() => {
      const s = Math.floor((Date.now() - began) / 1000)
      setElapsed(s)
      if (s >= LIMITS.audioMin * 60) rec.stop() // length limit (BR-02)
    }, 500)
  }

  return (
    <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
      {state === 'recording' ? (
        <div className="flex flex-wrap items-center gap-3">
          <span role="status" aria-live="polite" className="inline-flex items-center gap-2 text-sm font-medium text-red-800">
            <span aria-hidden="true">●</span> Recording {mmss(elapsed * 1000)}
          </span>
          <Button variant="secondary" onClick={() => recorder.current?.stop()}>
            Stop recording
          </Button>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="secondary" onClick={() => void start()}>
            <span aria-hidden="true">🎙</span> Record in the browser
          </Button>
          <span className="text-xs text-slate-600">{RECORDING_HINT}</span>
        </div>
      )}
      {error && <Alert kind="error">{error}</Alert>}
    </div>
  )
}
