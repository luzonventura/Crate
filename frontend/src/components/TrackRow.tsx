// Una fila de la biblioteca y, al abrirla, todo lo que se sabe de ese track.

import { memo, type ReactNode } from 'react'

import { api, errorText } from '../api/bridge'
import type { FileCopy, TrackItem } from '../api/types'
import { date, duration, size } from '../lib/format'
import { useApp } from '../state/context'
import {
  CheckIcon,
  ChevronIcon,
  CloseIcon,
  Eq,
  FolderIcon,
  LinkIcon,
  PlayIcon,
  StatusLed,
  TrashIcon,
} from './ui'

const LEVEL: Record<FileCopy['level'], { label: string; text: string }> = {
  confirmed: { label: 'Confirmada', text: 'text-ok' },
  sure: { label: 'Segura', text: 'text-chalk' },
  possible: { label: 'Posible', text: 'text-warn' },
}

export interface RecycleRequest {
  path: string
  name: string
  isDownload: boolean
}

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="min-w-0">
      <h3 className="label mb-3">{title}</h3>
      {children}
    </section>
  )
}

function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="flex gap-3 py-1 text-sm">
      <dt className="w-24 shrink-0 text-fog">{name}</dt>
      <dd className="min-w-0 break-words text-chalk">{children}</dd>
    </div>
  )
}

function Details({
  track,
  onRecycle,
}: {
  track: TrackItem
  onRecycle(request: RecycleRequest): void
}) {
  const { play, notify, reload } = useApp()
  const d = track.download
  const extra = d?.duration ? d.duration - track.duration : 0

  const run = (action: Promise<unknown>) => action.catch((err) => notify(errorText(err), 'error'))

  const decide = async (copy: FileCopy, decision: 'same' | 'different') => {
    try {
      await api.setDecision(track.key, copy.path, decision)
      await reload()
      notify(
        decision === 'same'
          ? 'Anotado: ya la tienes, no se buscará.'
          : 'Anotado: no es esta, no volverá a salir.',
        'ok',
      )
    } catch (err) {
      notify(errorText(err), 'error')
    }
  }

  return (
    <div className="grid gap-x-12 gap-y-8 border-t border-line bg-booth px-5 py-7 sm:px-8 lg:grid-cols-[1.15fr_1fr]">
      <div className="space-y-8">
        {d && (
          <Block title="El archivo">
            <p className="mb-3 font-mono text-[0.8rem] break-all text-chalk">{d.name}</p>
            <dl>
              <Fact name="Calidad">{d.quality}</Fact>
              <Fact name="Duración">
                <span className="timecode">{duration(d.duration)}</span>
                {extra >= 10 && (
                  <span className="ml-2 text-signal">{duration(extra)} más que en Spotify</span>
                )}
              </Fact>
              <Fact name="Tamaño">{size(d.size)}</Fact>
              <Fact name="Descargado">{date(d.date)}</Fact>
              {d.source_name && (
                <Fact name="Archivo original">
                  <span className="font-mono text-xs text-fog">{d.source_name}</span>
                </Fact>
              )}
            </dl>
            <div className="mt-4 flex flex-wrap gap-2">
              <button
                type="button"
                className="btn-ghost"
                onClick={() =>
                  play({ path: d.path, title: track.display, subtitle: d.mix || d.quality })
                }
              >
                <PlayIcon width={13} height={13} /> Escuchar
              </button>
              <button type="button" className="btn-ghost" onClick={() => run(api.reveal(d.path))}>
                <FolderIcon width={14} height={14} /> Mostrar en la carpeta
              </button>
              <button
                type="button"
                className="btn-danger"
                onClick={() => onRecycle({ path: d.path, name: d.name, isDownload: true })}
              >
                <TrashIcon width={14} height={14} /> A la Papelera
              </button>
            </div>
          </Block>
        )}

        {track.copies.length > 0 && (
          <Block title={d ? 'Otras copias en tu carpeta' : 'En tu carpeta'}>
            <ul className="divide-y divide-line border-y border-line">
              {track.copies.map((c) => (
                <li key={c.path} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm text-chalk" title={c.relative}>
                      {c.name}
                    </p>
                    <p className="timecode mt-0.5 text-xs text-fog">
                      <span className={LEVEL[c.level].text}>{LEVEL[c.level].label}</span>
                      {' · '}
                      {c.ext.toUpperCase()}
                      {c.kbps ? ` ${c.kbps} kbps` : ''} · {duration(c.duration)}
                    </p>
                  </div>
                  {c.level === 'possible' ? (
                    <div className="flex items-center gap-2">
                      <span className="voice text-base text-fog">¿Es la misma?</span>
                      <button
                        type="button"
                        className="btn border-line-strong px-3 py-1.5 text-chalk hover:border-ok hover:bg-ok hover:text-ink"
                        onClick={() => decide(c, 'same')}
                      >
                        <CheckIcon width={13} height={13} /> Sí
                      </button>
                      <button
                        type="button"
                        className="btn border-line-strong px-3 py-1.5 text-chalk hover:border-bad hover:bg-bad hover:text-ink"
                        onClick={() => decide(c, 'different')}
                      >
                        <CloseIcon width={13} height={13} /> No
                      </button>
                    </div>
                  ) : null}
                  <div className="flex items-center">
                    <button
                      type="button"
                      className="btn-icon"
                      aria-label={`Escuchar ${c.name}`}
                      onClick={() =>
                        play({ path: c.path, title: c.name, subtitle: 'En tu carpeta' })
                      }
                    >
                      <PlayIcon width={13} height={13} />
                    </button>
                    <button
                      type="button"
                      className="btn-icon"
                      aria-label={`Mostrar ${c.name} en la carpeta`}
                      onClick={() => run(api.reveal(c.path))}
                    >
                      <FolderIcon width={14} height={14} />
                    </button>
                    {(d || track.copies.length > 1) && (
                      <button
                        type="button"
                        className="btn-icon hover:!text-bad"
                        aria-label={`Enviar ${c.name} a la Papelera`}
                        onClick={() => onRecycle({ path: c.path, name: c.name, isDownload: false })}
                      >
                        <TrashIcon width={14} height={14} />
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
            {d && (
              <p className="mt-2 text-xs text-fog">
                Tienes este track más de una vez. Si sobra alguna, mándala a la Papelera.
              </p>
            )}
          </Block>
        )}

        {track.status === 'missing' && (
          <Block title="Por qué falta">
            {track.failures.length ? (
              <ul className="space-y-2 text-sm">
                {track.failures.map((f) => {
                  const [pass, ...rest] = f.split(': ')
                  return (
                    <li key={f} className="flex gap-3">
                      <span className="label w-20 shrink-0 pt-0.5 !text-signal">{pass}</span>
                      <span className="text-chalk/90">{rest.join(': ') || pass}</span>
                    </li>
                  )
                })}
              </ul>
            ) : (
              <p className="text-sm text-fog">Todavía no se ha buscado. Lánzalo en Descargar.</p>
            )}
          </Block>
        )}
      </div>

      <Block title="En Spotify">
        <dl>
          <Fact name="Título">{track.display}</Fact>
          {track.album && <Fact name="Álbum">{track.album}</Fact>}
          {track.label && <Fact name="Sello">{track.label}</Fact>}
          {track.year && <Fact name="Año">{track.year}</Fact>}
          {track.bpm ? <Fact name="BPM">{Math.round(track.bpm)}</Fact> : null}
          <Fact name="Duración">
            <span className="timecode">{duration(track.duration)}</span>
          </Fact>
          {track.added && <Fact name="Añadida">{date(track.added)}</Fact>}
        </dl>
        {track.spotify_uri.startsWith('spotify:track:') && (
          <button
            type="button"
            className="btn-ghost mt-4"
            onClick={() => run(api.openInSpotify(track.key))}
          >
            <LinkIcon width={14} height={14} /> Abrir en Spotify
          </button>
        )}
      </Block>
    </div>
  )
}

export const TrackRow = memo(function TrackRow({
  track,
  open,
  playingPath,
  onToggle,
  onRecycle,
}: {
  track: TrackItem
  open: boolean
  playingPath: string | null
  onToggle(key: string): void
  onRecycle(request: RecycleRequest): void
}) {
  const { play } = useApp()
  const d = track.download
  const listen = d?.path ?? track.copies.find((c) => c.level !== 'possible')?.path ?? null
  const isPlaying = listen !== null && listen === playingPath
  const length = d?.duration ?? track.duration
  const extra = d?.duration ? d.duration - track.duration : 0
  const detailId = `track-${track.position}`

  return (
    <li
      className={`[content-visibility:auto] [contain-intrinsic-size:auto_64px] ${open ? 'my-3 border border-line-strong' : ''}`}
    >
      <div
        className={`group grid grid-cols-[2.5rem_minmax(0,1fr)_auto] items-center gap-x-4 px-3 py-3 transition-colors sm:grid-cols-[3rem_minmax(0,1fr)_minmax(0,13rem)_8.5rem_4rem_auto] sm:px-4 ${
          open ? 'bg-booth' : 'hover:bg-booth'
        }`}
      >
        <span className="timecode text-xs text-fog/70">
          {String(track.position + 1).padStart(3, '0')}
        </span>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={detailId}
          onClick={() => onToggle(track.key)}
          className="min-w-0 text-left"
        >
          <span className="flex items-center gap-2">
            <span className="truncate text-[0.95rem] text-chalk">{track.title}</span>
            {track.fresh && (
              <span className="label shrink-0 rounded-[2px] bg-signal-deep px-1.5 py-px !text-[0.55rem] !text-chalk">
                Nuevo
              </span>
            )}
          </span>
          <span className="block truncate text-sm text-fog">{track.artists}</span>
        </button>
        <span className="voice hidden truncate text-lg text-fog sm:block" title={track.mix}>
          {track.mix}
        </span>
        <span className="hidden sm:block">
          <StatusLed status={track.status} />
        </span>
        <span className="timecode hidden text-right text-xs sm:block">
          <span className="text-chalk/85">{duration(length)}</span>
          {extra >= 10 && (
            <span className="block text-[0.65rem] text-signal">+{duration(extra)}</span>
          )}
        </span>
        <span className="flex items-center justify-end">
          <button
            type="button"
            className={`btn-icon ${isPlaying ? '!text-signal' : ''}`}
            disabled={!listen}
            aria-label={listen ? `Escuchar ${track.display}` : 'Sin archivo para escuchar'}
            onClick={() =>
              listen &&
              play({ path: listen, title: track.display, subtitle: track.mix || 'En tu carpeta' })
            }
          >
            {isPlaying ? <Eq /> : <PlayIcon width={13} height={13} />}
          </button>
          <button
            type="button"
            className="btn-icon"
            aria-label={open ? 'Cerrar detalles' : 'Ver detalles'}
            aria-expanded={open}
            aria-controls={detailId}
            onClick={() => onToggle(track.key)}
          >
            <ChevronIcon
              className={`transition-transform duration-300 ${open ? 'rotate-180' : ''}`}
            />
          </button>
        </span>
      </div>
      {open && (
        <div id={detailId}>
          <Details track={track} onRecycle={onRecycle} />
        </div>
      )}
    </li>
  )
})
