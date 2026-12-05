// Reproductor fijo abajo: escuchar un track (o una posible copia) sin salir de la app.

import { useEffect, useRef, useState } from 'react'

import { api, errorText } from '../api/bridge'
import { duration } from '../lib/format'
import { useApp } from '../state/context'
import { CloseIcon, Eq, PauseIcon, PlayIcon } from './ui'

export function Player() {
  const { playing, play, notify } = useApp()
  const audio = useRef<HTMLAudioElement>(null)
  const [url, setUrl] = useState<string | null>(null)
  const [paused, setPaused] = useState(true)
  const [time, setTime] = useState(0)
  const [length, setLength] = useState(0)

  useEffect(() => {
    if (!playing) return
    let alive = true
    api.audioUrl(playing.path).then(
      (next) => {
        if (!alive) return
        setTime(0)
        setLength(0)
        setUrl(next)
      },
      (err) => {
        if (!alive) return
        notify(errorText(err, 'No se puede escuchar este archivo.'), 'error')
        play(null)
      },
    )
    return () => {
      alive = false
    }
  }, [playing, play, notify])

  useEffect(() => {
    const el = audio.current
    if (!el || !url) return
    el.play().catch(() => setPaused(true))
  }, [url])

  if (!playing) return null

  const toggle = () => {
    const el = audio.current
    if (!el) return
    if (el.paused) void el.play()
    else el.pause()
  }

  return (
    <div
      role="region"
      aria-label="Reproductor"
      className="fixed inset-x-0 bottom-0 z-40 animate-rise border-t border-line-strong bg-booth [view-transition-name:player]"
    >
      {/* Son tracks de música: no hay diálogo que subtitular. */}
      {/* eslint-disable-next-line jsx-a11y/media-has-caption */}
      <audio
        ref={audio}
        src={url ?? undefined}
        preload="auto"
        onPlay={() => setPaused(false)}
        onPause={() => setPaused(true)}
        onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)}
        onLoadedMetadata={(e) => setLength(e.currentTarget.duration)}
        onEnded={() => setPaused(true)}
        onError={() => url && notify('El archivo no se ha podido reproducir.', 'error')}
      />
      {/* Progreso a todo el ancho, como la aguja de un plato. */}
      <div aria-hidden className="absolute inset-x-0 top-0 h-px bg-line">
        <div
          className="h-full origin-left bg-signal"
          style={{ transform: `scaleX(${length ? time / length : 0})` }}
        />
      </div>
      <div className="mx-auto flex h-16 max-w-[1400px] items-center gap-4 px-5 sm:px-10">
        <button
          type="button"
          onClick={toggle}
          disabled={!url}
          aria-label={paused ? 'Reproducir' : 'Pausa'}
          className="flex size-10 shrink-0 items-center justify-center rounded-full bg-paper text-ink transition-colors hover:bg-signal disabled:opacity-40"
        >
          {paused ? <PlayIcon /> : <PauseIcon />}
        </button>
        <div className="min-w-0 flex-1">
          <p className="flex items-center gap-2 truncate text-sm text-chalk">
            {!paused && <Eq className="text-signal" />}
            <span className="truncate">{playing.title}</span>
          </p>
          <p className="voice truncate text-base text-fog">{playing.subtitle}</p>
        </div>
        <input
          type="range"
          aria-label="Posición"
          min={0}
          max={length || 0}
          step={0.1}
          value={time}
          disabled={!length}
          onChange={(e) => {
            const el = audio.current
            if (el) el.currentTime = Number(e.target.value)
          }}
          className="hidden w-[min(28rem,35vw)] accent-[var(--color-signal)] md:block"
        />
        <span className="timecode shrink-0 text-xs text-fog">
          {duration(time)} / {duration(length || null)}
        </span>
        <button
          type="button"
          className="btn-icon"
          aria-label="Cerrar el reproductor"
          onClick={() => play(null)}
        >
          <CloseIcon />
        </button>
      </div>
    </div>
  )
}
