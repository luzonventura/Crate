// Biblioteca: tu playlist contra tu carpeta. Cuánto tienes, en qué versión y qué falta.

import { useCallback, useDeferredValue, useMemo, useState } from 'react'

import { api, errorText } from '../api/bridge'
import type { Overview, TrackItem, TrackStatus } from '../api/types'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { Setup } from '../components/Setup'
import { TrackRow, type RecycleRequest } from '../components/TrackRow'
import { CloseIcon, DownloadIcon, FolderIcon, Notice, SearchIcon, Spinner } from '../components/ui'
import { date, fold, plural, shortPath, size, STATUS, STATUS_ORDER } from '../lib/format'
import { href } from '../lib/router'
import { useApp } from '../state/context'

type Filter = TrackStatus | 'all' | 'fresh' | 'review'
type Order = 'playlist' | 'recent'

/** La barra de la caja: cada estado ocupa lo que le toca. */
function Meter({
  overview,
  filter,
  onFilter,
}: {
  overview: Overview
  filter: Filter
  onFilter(f: Filter): void
}) {
  const total = overview.total || 1
  return (
    <div className="animate-rise [animation-delay:200ms]">
      <div
        className="flex h-2.5 w-full gap-[2px] overflow-hidden"
        role="img"
        aria-label={STATUS_ORDER.map((s) => `${STATUS[s].label}: ${overview.counts[s]}`).join(', ')}
      >
        {STATUS_ORDER.map((s, i) =>
          overview.counts[s] ? (
            <span
              key={s}
              className={`h-full origin-left animate-grow ${s === 'missing' ? 'hatch bg-bad/25' : STATUS[s].tone} ${
                filter !== 'all' && filter !== s ? 'opacity-25' : ''
              } transition-opacity duration-300`}
              style={{
                width: `${(overview.counts[s] / total) * 100}%`,
                animationDelay: `${250 + i * 70}ms`,
              }}
            />
          ) : null,
        )}
      </div>
      <ul className="mt-5 flex flex-wrap gap-x-7 gap-y-3">
        {STATUS_ORDER.map((s) => {
          const active = filter === s
          return (
            <li key={s}>
              <button
                type="button"
                title={STATUS[s].hint}
                aria-pressed={active}
                disabled={!overview.counts[s]}
                onClick={() => onFilter(active ? 'all' : s)}
                className={`group flex items-baseline gap-2 transition-opacity disabled:opacity-35 ${
                  filter !== 'all' && !active ? 'opacity-50 hover:opacity-100' : ''
                }`}
              >
                <span
                  aria-hidden
                  className={`size-1.5 self-center rounded-full ${STATUS[s].tone}`}
                />
                <span className="display text-2xl leading-none">{overview.counts[s]}</span>
                <span
                  className={`label transition-colors group-hover:!text-chalk ${active ? '!text-chalk' : ''}`}
                >
                  {STATUS[s].label}
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export function Library() {
  const { overview, overviewError, settings, playing, reload, notify } = useApp()
  const [filter, setFilter] = useState<Filter>('all')
  const [order, setOrder] = useState<Order>('playlist')
  const [query, setQuery] = useState('')
  const [openKey, setOpenKey] = useState<string | null>(null)
  const [recycle, setRecycle] = useState<RecycleRequest | null>(null)
  const [busy, setBusy] = useState(false)
  const [setupDone, setSetupDone] = useState(false)
  const deferredQuery = useDeferredValue(query)

  const toggle = useCallback((key: string) => {
    setOpenKey((current) => (current === key ? null : key))
  }, [])

  const tracks = overview?.tracks
  const review = useMemo(
    () => (tracks ?? []).filter((t) => t.copies.some((c) => c.level === 'possible')),
    [tracks],
  )
  const freshCount = useMemo(() => (tracks ?? []).filter((t) => t.fresh).length, [tracks])

  const visible = useMemo(() => {
    let list: TrackItem[] = tracks ?? []
    if (filter === 'fresh') list = list.filter((t) => t.fresh)
    else if (filter === 'review') list = review
    else if (filter !== 'all') list = list.filter((t) => t.status === filter)
    const q = fold(deferredQuery.trim())
    if (q) {
      const words = q.split(/\s+/)
      list = list.filter((t) => {
        const haystack = fold(`${t.display} ${t.mix} ${t.album} ${t.label}`)
        return words.every((w) => haystack.includes(w))
      })
    }
    if (order === 'recent') list = [...list].sort((a, b) => b.added.localeCompare(a.added))
    return list
  }, [tracks, filter, review, deferredQuery, order])

  if (overviewError) {
    return (
      <Notice
        tone="error"
        action={
          <button type="button" className="btn-ghost" onClick={() => void reload()}>
            Reintentar
          </button>
        }
      >
        {overviewError}
      </Notice>
    )
  }
  if (!overview || !settings) return <Spinner label="Leyendo tu playlist y tu carpeta" />

  const ready = overview.playlist && settings.values.music_dir && settings.music_dir_exists
  const account = settings.values.soulseek_user && settings.has_password
  // Sin carpeta o sin playlist no hay nada que enseñar. Sin cuenta sí, pero se recuerda una
  // vez por sesión (se puede saltar).
  if (!ready || (!account && !setupDone)) {
    return <Setup overview={overview} view={settings} onDone={() => setSetupDone(true)} />
  }

  const missing = overview.counts.missing
  const have = overview.total - missing

  const confirmRecycle = async () => {
    if (!recycle) return
    setBusy(true)
    try {
      await api.recycle(recycle.path)
      if (playing?.path === recycle.path) setOpenKey(null)
      await reload()
      notify('Enviado a la Papelera. Puedes recuperarlo desde allí.', 'ok')
      setRecycle(null)
    } catch (err) {
      notify(errorText(err), 'error')
    } finally {
      setBusy(false)
    }
  }

  const playlist = overview.playlist
  return (
    <div className="pb-10">
      <header className="booth-glow -mx-5 -mt-10 grid gap-10 px-5 pt-14 pb-12 sm:-mx-10 sm:-mt-12 sm:px-10 lg:grid-cols-[1fr_auto] lg:items-end">
        <div>
          <p className="label flex animate-rise flex-wrap items-center gap-3">
            <span className="led size-1.5 rounded-full bg-signal" />
            <span className="text-chalk">{playlist?.name}</span>
            <span aria-hidden className="h-3 w-px bg-line-strong" />
            <span>{shortPath(overview.music_dir)}</span>
            {overview.bytes > 0 && (
              <>
                <span aria-hidden className="h-3 w-px bg-line-strong" />
                <span>{size(overview.bytes)} descargados</span>
              </>
            )}
          </p>
          <h1 className="mt-6">
            <span className="line-mask">
              <span className="display text-[clamp(5rem,12vw,12rem)]">
                {have}
                <span className="text-fog/45"> / {overview.total}</span>
              </span>
            </span>
          </h1>
          <p className="voice mt-3 animate-rise text-[clamp(1.6rem,2.6vw,2.4rem)] leading-tight text-fog [animation-delay:120ms]">
            {missing === 0 ? (
              <>tienes toda la playlist. Nada que descargar.</>
            ) : (
              <>
                tracks en tu carpeta.{' '}
                <span className="text-chalk">
                  {missing === 1 ? 'Falta 1.' : `Faltan ${missing}.`}
                </span>
              </>
            )}
          </p>
        </div>
        <div className="flex animate-rise flex-wrap gap-3 [animation-delay:160ms] lg:flex-col lg:items-stretch">
          <a href={href({ name: 'sync' })} className="btn-signal">
            <DownloadIcon width={15} height={15} />
            {missing ? 'Descargar lo que falta' : 'Buscar novedades'}
          </a>
          <button
            type="button"
            className="btn-ghost"
            onClick={() => api.openMusicDir().catch((e) => notify(errorText(e), 'error'))}
          >
            <FolderIcon width={14} height={14} /> Abrir la carpeta
          </button>
        </div>
      </header>

      <Meter overview={overview} filter={filter} onFilter={setFilter} />

      {review.length > 0 && filter !== 'review' && (
        <div className="mt-8 animate-rise">
          <Notice
            tone="warn"
            action={
              <button type="button" className="btn-ghost" onClick={() => setFilter('review')}>
                Revisar
              </button>
            }
          >
            {review.length === 1
              ? 'Hay 1 archivo en tu carpeta que podría ser un track de la playlist, pero no dice el artista. ¿Es el mismo?'
              : `Hay ${review.length} archivos en tu carpeta que podrían ser tracks de la playlist, pero no dicen el artista. ¿Son los mismos?`}
          </Notice>
        </div>
      )}

      <section aria-labelledby="tracks" className="mt-12">
        <div className="sticky top-12 z-30 -mx-1 flex flex-wrap items-center gap-3 border-b border-line bg-ink px-1 pt-3 pb-3">
          <h2 id="tracks" className="sr-only">
            Tracks
          </h2>
          <label className="relative min-w-56 flex-1">
            <span className="sr-only">Buscar</span>
            <SearchIcon className="pointer-events-none absolute top-1/2 left-3.5 -translate-y-1/2 text-fog" />
            <input
              type="search"
              className="field pl-10"
              placeholder="Buscar artista, título, sello…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <div role="group" aria-label="Mostrar" className="flex flex-wrap gap-1.5">
            {(
              [
                ['all', 'Todos'],
                ['missing', 'Faltan'],
                ['fresh', `Nuevos${freshCount ? ` · ${freshCount}` : ''}`],
                ...(review.length ? [['review', `Por revisar · ${review.length}`]] : []),
              ] as [Filter, string][]
            ).map(([value, text]) => (
              <button
                key={value}
                type="button"
                aria-pressed={filter === value}
                onClick={() => setFilter(value)}
                className={`btn px-3 py-2 ${
                  filter === value
                    ? 'border-signal bg-signal/10 text-chalk'
                    : 'border-line text-fog hover:border-line-strong hover:text-chalk'
                }`}
              >
                {text}
              </button>
            ))}
          </div>
          <label className="flex items-center gap-2">
            <span className="label">Orden</span>
            <select
              className="field w-auto py-2 pr-8 text-sm"
              value={order}
              onChange={(e) => setOrder(e.target.value as Order)}
            >
              <option value="playlist">Como en la playlist</option>
              <option value="recent">Añadidos recientes</option>
            </select>
          </label>
        </div>

        {filter !== 'all' && (
          <p className="label mt-4 flex items-center gap-3">
            {plural(visible.length, 'track', 'tracks')}
            {filter in STATUS && <span>· {STATUS[filter as TrackStatus].hint}</span>}
            <button
              type="button"
              className="link inline-flex items-center gap-1 !text-chalk"
              onClick={() => setFilter('all')}
            >
              <CloseIcon width={11} height={11} /> Quitar filtro
            </button>
          </p>
        )}

        {visible.length === 0 ? (
          <div className="hatch mt-6 border border-line px-8 py-14 text-center">
            <p className="display text-3xl">Nada por aquí</p>
            <p className="voice mt-2 text-xl text-fog">
              {query ? 'Ningún track coincide con la búsqueda.' : 'No hay tracks en este grupo.'}
            </p>
          </div>
        ) : (
          <ul className="mt-2 divide-y divide-line">
            {visible.map((t) => (
              <TrackRow
                key={t.key}
                track={t}
                open={openKey === t.key}
                playingPath={playing?.path ?? null}
                onToggle={toggle}
                onRecycle={setRecycle}
              />
            ))}
          </ul>
        )}
        {playlist && (
          <p className="label mt-8 text-center">
            Playlist importada el {date(playlist.imported_at)} ·{' '}
            <a href={href({ name: 'settings' })} className="link !text-chalk">
              importar una nueva
            </a>
          </p>
        )}
      </section>

      <ConfirmDialog
        open={recycle !== null}
        kicker="Papelera"
        title="¿Enviar a la Papelera?"
        subject={recycle?.name}
        confirmLabel="Enviar a la Papelera"
        busy={busy}
        onConfirm={confirmRecycle}
        onClose={() => setRecycle(null)}
      >
        {recycle?.isDownload
          ? 'El archivo se quita de tu carpeta y el track vuelve a «Falta»: se buscará en la próxima descarga.'
          : 'Solo se quita esta copia. Puedes recuperarla desde la Papelera de Windows.'}
      </ConfirmDialog>
    </div>
  )
}
