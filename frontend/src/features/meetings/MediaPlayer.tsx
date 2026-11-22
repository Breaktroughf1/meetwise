import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react'
import { mmss } from '../../lib/dates'
import { supabase } from '../../lib/supabase'

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').replace(/\/$/, '')

export type MediaPlayerHandle = {
  seekTo: (ms: number, play?: boolean) => void
}

export type MediaPlayerProps = {
  meetingId: string
  sourceType: string
  durationSeconds: number | null
  currentTimeMs: number
  onTimeUpdate?: (ms: number) => void
}

export const MediaPlayer = forwardRef<MediaPlayerHandle, MediaPlayerProps>(function MediaPlayer(
  { meetingId, sourceType, durationSeconds, onTimeUpdate },
  ref,
) {
  const mediaRef = useRef<HTMLMediaElement | null>(null)
  const [isPlaying, setIsPlaying] = useState(false)
  const [currentMs, setCurrentMs] = useState(0)
  const [durationMs, setDurationMs] = useState((durationSeconds ?? 0) * 1000)
  const [playbackRate, setPlaybackRate] = useState(1)
  const [volume, setVolume] = useState(1)
  const [isMuted, setIsMuted] = useState(false)
  const [mediaSrc, setMediaSrc] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [isVideoExpanded, setIsVideoExpanded] = useState(true)

  const isVideo = sourceType === 'video'

  useEffect(() => {
    let active = true
    async function initSrc() {
      try {
        const { data } = await supabase.auth.getSession()
        const token = data.session?.access_token
        if (!active) return
        const url = `${BASE_URL}/api/meetings/${meetingId}/media${
          token ? `?token=${encodeURIComponent(token)}` : ''
        }`
        setMediaSrc(url)
      } catch (err) {
        if (active) setLoadError((err as Error).message)
      }
    }
    void initSrc()
    return () => {
      active = false
    }
  }, [meetingId])

  useImperativeHandle(ref, () => ({
    seekTo(ms: number, play = true) {
      if (mediaRef.current) {
        mediaRef.current.currentTime = ms / 1000
        setCurrentMs(ms)
        if (play) {
          mediaRef.current.play().catch(() => {})
        }
      }
    },
  }))

  const handleTimeUpdate = () => {
    if (!mediaRef.current) return
    const ms = Math.floor(mediaRef.current.currentTime * 1000)
    setCurrentMs(ms)
    onTimeUpdate?.(ms)
  }

  const handleLoadedMetadata = () => {
    if (mediaRef.current && mediaRef.current.duration) {
      setDurationMs(Math.floor(mediaRef.current.duration * 1000))
    }
  }

  const togglePlay = () => {
    if (!mediaRef.current) return
    if (isPlaying) {
      mediaRef.current.pause()
    } else {
      mediaRef.current.play().catch(() => {})
    }
  }

  const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
    const ms = Number(e.target.value)
    setCurrentMs(ms)
    if (mediaRef.current) {
      mediaRef.current.currentTime = ms / 1000
    }
  }

  const skip = (deltaSeconds: number) => {
    if (!mediaRef.current) return
    const nextTime = Math.max(0, Math.min(mediaRef.current.duration || 0, mediaRef.current.currentTime + deltaSeconds))
    mediaRef.current.currentTime = nextTime
    setCurrentMs(Math.floor(nextTime * 1000))
  }

  const handleRateChange = (rate: number) => {
    setPlaybackRate(rate)
    if (mediaRef.current) {
      mediaRef.current.playbackRate = rate
    }
  }

  const handleVolumeChange = (newVol: number) => {
    setVolume(newVol)
    setIsMuted(newVol === 0)
    if (mediaRef.current) {
      mediaRef.current.volume = newVol
      mediaRef.current.muted = newVol === 0
    }
  }

  const toggleMute = () => {
    if (!mediaRef.current) return
    const nextMuted = !isMuted
    setIsMuted(nextMuted)
    mediaRef.current.muted = nextMuted
  }

  if (loadError) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">
        Failed to load media: {loadError}
      </div>
    )
  }

  if (!mediaSrc) {
    return null
  }

  return (
    <div
      aria-label="Meeting media player"
      className="sticky top-2 z-20 rounded-xl border border-slate-200 bg-white/95 p-3 shadow-md backdrop-blur-sm transition-all"
    >
      {isVideo && (
        <div className="relative mb-3 overflow-hidden rounded-lg bg-black">
          {isVideoExpanded ? (
            <video
              ref={mediaRef as React.RefObject<HTMLVideoElement>}
              src={mediaSrc}
              className="max-h-80 w-full object-contain"
              onTimeUpdate={handleTimeUpdate}
              onLoadedMetadata={handleLoadedMetadata}
              onPlay={() => setIsPlaying(true)}
              onPause={() => setIsPlaying(false)}
              onEnded={() => setIsPlaying(false)}
              controls={false}
              playsInline
            />
          ) : (
            <audio
              ref={mediaRef as React.RefObject<HTMLAudioElement>}
              src={mediaSrc}
              onTimeUpdate={handleTimeUpdate}
              onLoadedMetadata={handleLoadedMetadata}
              onPlay={() => setIsPlaying(true)}
              onPause={() => setIsPlaying(false)}
              onEnded={() => setIsPlaying(false)}
            />
          )}

          <button
            type="button"
            onClick={() => setIsVideoExpanded((v) => !v)}
            className="absolute top-2 right-2 rounded bg-black/60 px-2 py-1 text-xs font-medium text-white hover:bg-black/80"
            title={isVideoExpanded ? 'Collapse video' : 'Expand video'}
          >
            {isVideoExpanded ? 'Hide Video' : 'Show Video'}
          </button>
        </div>
      )}

      {!isVideo && (
        <audio
          ref={mediaRef as React.RefObject<HTMLAudioElement>}
          src={mediaSrc}
          onTimeUpdate={handleTimeUpdate}
          onLoadedMetadata={handleLoadedMetadata}
          onPlay={() => setIsPlaying(true)}
          onPause={() => setIsPlaying(false)}
          onEnded={() => setIsPlaying(false)}
        />
      )}

      {/* Scrubber progress slider */}
      <div className="flex items-center gap-3">
        <span className="font-mono text-xs font-medium text-slate-600">{mmss(currentMs)}</span>
        <input
          type="range"
          min={0}
          max={durationMs || 100}
          value={currentMs}
          onChange={handleSeek}
          className="h-2 flex-1 cursor-pointer appearance-none rounded-lg bg-slate-200 accent-indigo-600 focus:outline-none"
          aria-label="Timeline scrubber"
        />
        <span className="font-mono text-xs font-medium text-slate-500">{mmss(durationMs)}</span>
      </div>

      {/* Control bar */}
      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2 text-sm">
        <div className="flex items-center gap-2">
          {/* Skip -10s */}
          <button
            type="button"
            onClick={() => skip(-10)}
            className="rounded p-1.5 text-slate-600 hover:bg-slate-100"
            title="Rewind 10 seconds"
            aria-label="Rewind 10 seconds"
          >
            <span className="text-xs font-semibold">↺ 10s</span>
          </button>

          {/* Play/Pause */}
          <button
            type="button"
            onClick={togglePlay}
            className="flex h-9 w-9 items-center justify-center rounded-full bg-indigo-600 text-white shadow hover:bg-indigo-700 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
            title={isPlaying ? 'Pause' : 'Play'}
            aria-label={isPlaying ? 'Pause' : 'Play'}
          >
            {isPlaying ? (
              <span className="text-sm font-bold">❚❚</span>
            ) : (
              <span className="ml-0.5 text-sm font-bold">▶</span>
            )}
          </button>

          {/* Skip +10s */}
          <button
            type="button"
            onClick={() => skip(10)}
            className="rounded p-1.5 text-slate-600 hover:bg-slate-100"
            title="Fast forward 10 seconds"
            aria-label="Fast forward 10 seconds"
          >
            <span className="text-xs font-semibold">10s ↻</span>
          </button>

          {/* Speed selector */}
          <div className="ml-2 flex items-center gap-1 rounded-md bg-slate-100 p-0.5">
            {[0.75, 1, 1.25, 1.5, 2].map((rate) => (
              <button
                key={rate}
                type="button"
                onClick={() => handleRateChange(rate)}
                className={`rounded px-1.5 py-0.5 text-xs font-medium transition-colors ${
                  playbackRate === rate ? 'bg-white text-indigo-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {rate}x
              </button>
            ))}
          </div>
        </div>

        {/* Volume & Mute */}
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={toggleMute}
            className="p-1 text-slate-600 hover:text-slate-900"
            aria-label={isMuted ? 'Unmute' : 'Mute'}
          >
            {isMuted || volume === 0 ? '🔇' : '🔊'}
          </button>
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={isMuted ? 0 : volume}
            onChange={(e) => handleVolumeChange(Number(e.target.value))}
            className="h-1.5 w-16 cursor-pointer appearance-none rounded-lg bg-slate-200 accent-indigo-600"
            aria-label="Volume slider"
          />
        </div>
      </div>
    </div>
  )
})
