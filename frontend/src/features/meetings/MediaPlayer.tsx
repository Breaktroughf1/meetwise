import { Pause, Play, RotateCcw, RotateCw, Volume2, VolumeX } from 'lucide-react'
import { Icon } from '../../components/ui'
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
      <div className="rounded-lg border border-danger/40 bg-danger-bg p-3 text-small text-danger">
        Failed to load media: {loadError}
      </div>
    )
  }

  if (!mediaSrc) {
    return null
  }

  return (
    <section
      aria-label="Meeting media player"
      className="sticky top-2 z-20 rounded-lg border border-border bg-surface p-3 shadow-2 backdrop-blur-sm transition-all"
    >
      {isVideo && (
        <div className="relative mb-3 overflow-hidden rounded-lg bg-text">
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
            className="absolute top-2 right-2 rounded-sm bg-text px-2 py-1 text-caption font-medium text-on-accent hover:bg-text"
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
        <span className="font-mono text-caption font-medium text-muted">{mmss(currentMs)}</span>
        <input
          type="range"
          min={0}
          max={durationMs || 100}
          value={currentMs}
          onChange={handleSeek}
          className="h-2 flex-1 cursor-pointer appearance-none rounded-lg bg-border accent-accent focus:outline-none"
          aria-label="Position in the recording"
        />
        <span className="font-mono text-caption font-medium text-muted">{mmss(durationMs)}</span>
      </div>

      {/* Control bar */}
      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2 text-small">
        <div className="flex items-center gap-2">
          {/* Skip -10s */}
          <button
            type="button"
            onClick={() => skip(-10)}
            className="inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-caption font-semibold text-muted hover:bg-sunken hover:text-text"
            title="Rewind 10 seconds"
            aria-label="Rewind 10 seconds"
          >
            <Icon as={RotateCcw} size="sm" />
            10s
          </button>

          {/* Play/Pause */}
          <button
            type="button"
            onClick={togglePlay}
            className="flex size-11 items-center justify-center rounded-full bg-accent text-on-accent shadow-1 transition-transform duration-(--mw-duration-press) ease-press hover:bg-accent-hover active:scale-(--mw-scale-press)"
            title={isPlaying ? 'Pause' : 'Play'}
            aria-label={isPlaying ? 'Pause' : 'Play'}
          >
            <Icon as={isPlaying ? Pause : Play} className={isPlaying ? undefined : 'ml-0.5'} />
          </button>

          {/* Skip +10s */}
          <button
            type="button"
            onClick={() => skip(10)}
            className="inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-caption font-semibold text-muted hover:bg-sunken hover:text-text"
            title="Fast forward 10 seconds"
            aria-label="Fast forward 10 seconds"
          >
            10s
            <Icon as={RotateCw} size="sm" />
          </button>

          {/* Speed selector */}
          <div className="ml-2 flex items-center gap-1 rounded-md bg-sunken p-0.5">
            {[0.75, 1, 1.25, 1.5, 2].map((rate) => (
              <button
                key={rate}
                type="button"
                onClick={() => handleRateChange(rate)}
                aria-pressed={playbackRate === rate}
                aria-label={`Playback speed ${rate}x`}
                className={`min-h-9 rounded-sm px-2 text-caption font-medium tabular-nums transition-colors ${
                  playbackRate === rate ? 'bg-surface text-accent shadow-1' : 'text-muted hover:text-text'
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
            className="flex size-11 items-center justify-center rounded-sm text-muted hover:bg-sunken hover:text-text"
            aria-label={isMuted ? 'Unmute' : 'Mute'}
          >
            <Icon as={isMuted || volume === 0 ? VolumeX : Volume2} />
          </button>
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={isMuted ? 0 : volume}
            onChange={(e) => handleVolumeChange(Number(e.target.value))}
            className="h-1.5 w-16 cursor-pointer appearance-none rounded-lg bg-border accent-accent"
            aria-label="Volume"
          />
        </div>
      </div>
    </section>
  )
})
