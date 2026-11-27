import { LIMITS, message } from '../../lib/messages'

// webm: only from the in-browser recorder (ING-08); the file picker offers MP3, WAV and M4A.
const AUDIO_EXT = ['mp3', 'wav', 'm4a', 'webm']
export const VIDEO_EXT = ['mp4', 'webm', 'mov', 'mkv']
const MB = 1024 * 1024

export function extensionOf(name: string): string {
  const dot = name.lastIndexOf('.')
  return dot >= 0 ? name.slice(dot + 1).toLowerCase() : ''
}

/** Client-side checks (FSD S-04). Returns an FSD error message, or null when OK. */
export function checkAudioFile(file: File): string | null {
  if (!AUDIO_EXT.includes(extensionOf(file.name))) return message('E-UPL-01')
  if (file.size === 0) return message('E-UPL-04')
  if (file.size > LIMITS.audioMb * MB) return message('E-UPL-02', { limit: String(LIMITS.audioMb) })
  return null
}

export function checkVideoFile(file: File): string | null {
  if (!VIDEO_EXT.includes(extensionOf(file.name))) return message('E-UPL-01')
  if (file.size === 0) return message('E-UPL-04')
  if (file.size > LIMITS.audioMb * MB) return message('E-UPL-02', { limit: String(LIMITS.audioMb) })
  return null
}

export const TRANSCRIPT_EXT = ['txt', 'docx', 'vtt', 'srt']

export function checkTranscriptFile(file: File): string | null {
  if (!TRANSCRIPT_EXT.includes(extensionOf(file.name))) return message('E-UPL-01')
  if (file.size === 0) return message('E-UPL-04')
  if (file.size > LIMITS.transcriptMb * MB)
    return message('E-UPL-02', { limit: String(LIMITS.transcriptMb) })
  return null
}

/** Reads duration from the browser's audio metadata; null if the browser can't tell. */
export function readAudioDuration(file: File): Promise<number | null> {
  return new Promise((resolve) => {
    if (typeof URL.createObjectURL !== 'function') return resolve(null)
    const url = URL.createObjectURL(file)
    const audio = new Audio()
    const done = (value: number | null) => {
      URL.revokeObjectURL(url)
      resolve(value)
    }
    audio.preload = 'metadata'
    audio.onloadedmetadata = () => done(Number.isFinite(audio.duration) ? audio.duration : null)
    audio.onerror = () => done(null)
    setTimeout(() => done(null), 5000)
    audio.src = url
  })
}

/** Reads duration from the browser's video metadata; null if the browser can't tell. */
export function readVideoDuration(file: File): Promise<number | null> {
  return new Promise((resolve) => {
    if (typeof URL.createObjectURL !== 'function') return resolve(null)
    const url = URL.createObjectURL(file)
    const video = document.createElement('video')
    const done = (value: number | null) => {
      URL.revokeObjectURL(url)
      resolve(value)
    }
    video.preload = 'metadata'
    video.onloadedmetadata = () => done(Number.isFinite(video.duration) ? video.duration : null)
    video.onerror = () => done(null)
    setTimeout(() => done(null), 5000)
    video.src = url
  })
}

export function checkDuration(seconds: number | null): string | null {
  if (seconds !== null && seconds > LIMITS.audioMin * 60)
    return message('E-UPL-03', { limit: String(LIMITS.audioMin) })
  return null
}
