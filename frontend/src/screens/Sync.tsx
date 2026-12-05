// Descargar: lanzar una descarga, verla en directo y ver qué dejó la última.

import { useEffect, useId, useRef, useState, type ReactNode } from 'react'

import type { Batch, BatchItem, PassState, Progress } from '../api/types'
import { Eq, Notice, Spinner, StatusLed } from '../components/ui'
import { date, plural } from '../lib/format'
import { href } from '../lib/router'
import { useApp } from '../state/context'

const PASSES: Pick<PassState, 'mode' | 'label' | 'detail'>[] = [
  { mode: 'by_name', label: 'Extended', detail: 'La versión Extended, buscada por su nombre.' },
  {
    mode: 'by_length',
    label: 'Más larga',
    detail: 'Cualquier versión más larga que la de Spotify, aunque no diga Extended.',
  },
  { mode: 'original', label: 'Original', detail: 'La misma versión que en Spotify.' },
  { mode: 'mp3', label: 'MP3 320', detail: 'Lo que no existe en WAV, FLAC ni AIFF.' },
]

type Scope = 'all' | 'first' | 'last'

const PHASE: Record<Progress['phase'], string> = {
  preparing: 'Preparando',
  scanning: 'Revisando tu carpeta',
  searching: 'Buscando',
  finishing: 'Terminando',
  idle: 'Parada',
}

function Section({
  title,
  aside,
  children,
}: {
  title: ReactNode
  aside?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="border-t border-line py-10">
      <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
        <h2 className="display text-[clamp(2.2rem,4vw,3.4rem)]">{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  )
}

/** Las cuatro pasadas, de la mejor versión a la más sencilla. En directo, con su avance. */
function Passes({ passes, live }: { passes: PassState[] | null; live: boolean }) {
  return (
    <ol className="grid gap-px overflow-hidden border border-line bg-line sm:grid-cols-2 lg:grid-cols-4">
      {PASSES.map((base, i) => {
        const p = passes?.find((x) => x.mode === base.mode)
        const status = p?.status ?? 'pending'
        const running = live && status === 'running'
        const ratio = p && p.total ? p.done / p.total : 0
        return (
          <li
            key={base.mode}
            className={`relative bg-ink p-5 transition-colors ${running ? 'bg-booth' : ''}`}
          >
            <div className="flex items-center justify-between">
              <span className="timecode text-xs text-fog">0{i + 1}</span>
              {passes && (
                <span
                  className={`label ${
                    running
                      ? '!text-signal'
                      : status === 'done'
                        ? '!text-chalk'
                        : status === 'skipped'
                          ? '!text-fog/60'
                          : ''
                  }`}
                >
                  {running ? (
                    <span className="inline-flex items-center gap-2">
                      <Eq /> En curso
                    </span>
                  ) : status === 'done' ? (
                    'Hecha'
                  ) : status === 'skipped' ? (
                    'No hizo falta'
                  ) : (
                    'Pendiente'
                  )}
                </span>
              )}
            </div>
            <h3 className={`display mt-5 text-3xl ${status === 'skipped' ? 'text-fog/50' : ''}`}>
              {base.label}
            </h3>
            <p className="mt-2 min-h-10 text-sm leading-snug text-fog">{base.detail}</p>
            {passes && (
              <>
                <div className="mt-5 h-px w-full bg-line-strong">
                  <div
                    className="h-full origin-left bg-signal transition-transform duration-500"
                    style={{ transform: `scaleX(${ratio})` }}
                  />
                </div>
                <p className="timecode mt-2 flex justify-between text-xs text-fog">
                  <span>{p && p.total ? `${p.done} / ${p.total}` : '–'}</span>
                  <span className={p?.found ? 'text-signal' : ''}>
                    {p && (p.found || status === 'done') ? `${p.found} conseguidos` : ''}
                  </span>
                </p>
              </>
            )}
          </li>
        )
      })}
    </ol>
  )
}

function Live({ progress, onStop }: { progress: Progress; onStop(): void }) {
  const [stopping, setStopping] = useState(false)
  return (
    <div className="animate-rise">
      <div className="booth-glow grid gap-8 border border-line-strong p-7 sm:p-9 lg:grid-cols-[1fr_auto] lg:items-end">
        <div className="min-w-0">
          <p className="label flex items-center gap-2.5 !text-signal">
            <span className="led size-1.5 animate-pulse-dot rounded-full bg-signal" />
            {progress.check_only ? 'Revisando' : PHASE[progress.phase]}
          </p>
          <p className="display mt-5 truncate text-[clamp(2.4rem,5vw,4.4rem)]">
            {progress.current ?? progress.message ?? '…'}
          </p>
          <p className="voice mt-2 text-2xl text-fog">
            {progress.current_state === 'downloading'
              ? 'descargando…'
              : progress.current_state === 'searching'
                ? 'buscando…'
                : progress.current
                  ? ''
                  : progress.message}
          </p>
        </div>
        <div className="flex items-end gap-8">
          {!progress.check_only && (
            <div className="text-right">
              <p className="display text-6xl text-signal">{progress.downloaded}</p>
              <p className="label mt-1">de {progress.searched} conseguidos</p>
            </div>
          )}
          <button
            type="button"
            className="btn-danger"
            disabled={stopping}
            onClick={() => {
              setStopping(true)
              onStop()
            }}
          >
            {stopping ? 'Parando…' : 'Parar'}
          </button>
        </div>
      </div>
      {!progress.check_only && (
        <div className="mt-6">
          <Passes passes={progress.passes} live />
        </div>
      )}
      <p className="mt-4 text-xs text-fog">
        Puedes seguir usando la app o cerrarla. Si la cierras, la descarga se para y lo ya
        descargado se queda.
      </p>
    </div>
  )
}

function Options({
  missing,
  canDownload,
  onStart,
}: {
  missing: number
  canDownload: boolean
  onStart(options: { limit: number | null; from_end: boolean; check_only: boolean }): void
}) {
  const [scope, setScope] = useState<Scope>('all')
  const [count, setCount] = useState(20)
  const [checkOnly, setCheckOnly] = useState(false)
  const countId = useId()
  const valid = scope === 'all' || (Number.isInteger(count) && count >= 1)

  const choice = (value: Scope, children: ReactNode) => (
    <label
      className={`flex cursor-pointer items-center gap-3 border px-4 py-3.5 transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-signal ${
        scope === value ? 'border-signal bg-booth' : 'border-line hover:border-line-strong'
      }`}
    >
      <input
        type="radio"
        name="scope"
        className="sr-only"
        checked={scope === value}
        onChange={() => setScope(value)}
      />
      <span
        aria-hidden
        className={`size-3 shrink-0 rounded-full border ${
          scope === value ? 'border-signal bg-signal' : 'border-line-strong'
        }`}
      />
      <span className="flex flex-wrap items-center gap-2 text-sm">{children}</span>
    </label>
  )

  const countInput = (
    <input
      id={countId}
      type="number"
      min={1}
      max={10000}
      aria-label="Número de tracks"
      className="field timecode w-20 px-2 py-1 text-center"
      value={Number.isNaN(count) ? '' : count}
      onChange={(e) => setCount(e.target.valueAsNumber)}
      onFocus={(e) => e.target.select()}
    />
  )

  return (
    <div className="grid gap-10 lg:grid-cols-[1fr_20rem]">
      <fieldset className="space-y-2.5">
        <legend className="label mb-4">Qué tracks de la playlist</legend>
        {choice(
          'all',
          <>
            Todos <span className="text-fog">· se busca lo que falta ({missing})</span>
          </>,
        )}
        {choice('first', <>Los primeros {countInput} de la playlist</>)}
        {choice('last', <>Los {countInput} últimos que añadiste</>)}
      </fieldset>

      <div className="flex flex-col justify-between gap-6">
        <label className="flex cursor-pointer items-start gap-3 text-sm">
          <input
            type="checkbox"
            className="mt-0.5 size-4 accent-[var(--color-signal)]"
            checked={checkOnly}
            onChange={(e) => setCheckOnly(e.target.checked)}
          />
          <span>
            Solo revisar
            <span className="mt-1 block text-xs leading-relaxed text-fog">
              Mira qué tienes y corrige nombres, sin descargar nada.
            </span>
          </span>
        </label>
        <button
          type="button"
          className="btn-signal py-4 text-[0.8rem]"
          disabled={!valid || (!checkOnly && !canDownload)}
          onClick={() =>
            onStart({
              limit: scope === 'all' ? null : count,
              from_end: scope === 'last',
              check_only: checkOnly,
            })
          }
        >
          {checkOnly ? 'Revisar mi carpeta' : 'Empezar a descargar'}
        </button>
      </div>
    </div>
  )
}

function Log({ lines, live }: { lines: string[]; live: boolean }) {
  const box = useRef<HTMLPreElement>(null)
  const [open, setOpen] = useState(false)
  useEffect(() => {
    const el = box.current
    if (el && open) el.scrollTop = el.scrollHeight
  }, [lines, open])
  if (!lines.length) return null
  return (
    <details
      className="group mt-8 border border-line"
      open={open}
      onToggle={(e) => setOpen(e.currentTarget.open)}
    >
      <summary className="label flex cursor-pointer list-none items-center justify-between px-4 py-3 hover:!text-chalk">
        <span className="flex items-center gap-2">
          {live && <span className="size-1.5 animate-pulse-dot rounded-full bg-signal" />}
          Registro detallado · {lines.length} líneas
        </span>
        <span className="transition-transform group-open:rotate-180">▾</span>
      </summary>
      <pre
        ref={box}
        className="max-h-80 overflow-auto border-t border-line bg-booth px-4 py-3 font-mono text-[0.72rem] leading-relaxed whitespace-pre-wrap text-fog"
      >
        {lines.join('\n')}
      </pre>
    </details>
  )
}

const VISIBLE = 8

function BatchList({
  title,
  items,
  render,
  empty,
}: {
  title: string
  items: BatchItem[]
  render(item: BatchItem): ReactNode
  empty: string
}) {
  const [all, setAll] = useState(false)
  const shown = all ? items : items.slice(0, VISIBLE)
  return (
    <div className="min-w-0">
      <h3 className="label mb-3 flex items-baseline gap-2">
        <span className="display text-3xl !text-chalk">{items.length}</span> {title}
      </h3>
      {items.length === 0 ? (
        <p className="voice text-lg text-fog">{empty}</p>
      ) : (
        <ul className="divide-y divide-line border-y border-line">
          {shown.map((item) => (
            <li key={item.key} className="py-3">
              {render(item)}
            </li>
          ))}
        </ul>
      )}
      {items.length > VISIBLE && (
        <button type="button" className="label link mt-3 !text-chalk" onClick={() => setAll(!all)}>
          {all ? 'Ver menos' : `Ver los ${items.length}`}
        </button>
      )}
    </div>
  )
}

function LastBatch({ batch }: { batch: Batch }) {
  const status =
    batch.status === 'running'
      ? 'Se cortó a medias'
      : batch.status === 'stopped'
        ? 'Parada a mano'
        : 'Terminada'
  return (
    <Section
      title={
        <>
          Última descarga <span className="voice text-fog normal-case">{date(batch.started)}</span>
        </>
      }
      aside={
        <p className="label">
          {status} · {plural(batch.searched, 'track buscado', 'tracks buscados')}
        </p>
      }
    >
      {batch.searched === 0 ? (
        <p className="voice text-2xl text-fog">No faltaba nada: no hubo que buscar.</p>
      ) : (
        <div className="grid gap-10 lg:grid-cols-2">
          <BatchList
            title="Descargados"
            items={batch.downloaded}
            empty="Esta vez no se consiguió nada."
            render={(item) => (
              <div className="flex items-center justify-between gap-4">
                <div className="min-w-0">
                  <p className="truncate text-sm text-chalk">{item.name}</p>
                  <p className="mt-0.5 text-xs text-fog">
                    {item.quality}
                    {item.replaced_mp3 && ' · sustituye al MP3 (enviado a la Papelera)'}
                  </p>
                </div>
                <StatusLed status={item.is_mp3 ? 'mp3' : (item.category ?? 'original')} />
              </div>
            )}
          />
          <BatchList
            title="Sin conseguir"
            items={batch.missing}
            empty="Se consiguió todo lo que se buscó."
            render={(item) => (
              <div className="min-w-0">
                <p className="truncate text-sm text-chalk">{item.name}</p>
                <p className="mt-0.5 text-xs text-fog">{item.reason}</p>
              </div>
            )}
          />
        </div>
      )}
    </Section>
  )
}

export function Sync() {
  const { overview, settings, progress, log, lastBatch, startSync, stopSync } = useApp()

  if (!overview || !settings) return <Spinner />

  const running = Boolean(progress?.running)
  const missing = overview.counts.missing
  const canDownload = Boolean(settings.values.soulseek_user && settings.has_password)
  const ready = overview.playlist && settings.music_dir_exists

  return (
    <div className="pb-10">
      <header className="booth-glow -mx-5 -mt-10 px-5 pt-14 pb-12 sm:-mx-10 sm:-mt-12 sm:px-10">
        <p className="label animate-rise">Descargar</p>
        <h1 className="mt-5">
          <span className="line-mask">
            <span className="display text-[clamp(4rem,9vw,9rem)]">Descargar</span>
          </span>
        </h1>
        <p className="voice mt-3 max-w-3xl animate-rise text-2xl leading-snug text-fog [animation-delay:120ms]">
          Crate busca lo que te falta en cuatro pasadas, de la mejor versión a la más sencilla, y lo
          deja en tu carpeta en WAV.
        </p>
      </header>

      {!ready ? (
        <Notice
          tone="warn"
          action={
            <a href="#/" className="btn-ghost">
              Primeros pasos
            </a>
          }
        >
          Antes elige tu carpeta de música e importa tu playlist.
        </Notice>
      ) : running && progress ? (
        <Live progress={progress} onStop={() => void stopSync()} />
      ) : (
        <div className="animate-rise space-y-8">
          {!canDownload && (
            <Notice
              tone="warn"
              action={
                <a href={href({ name: 'settings' })} className="btn-ghost">
                  Ir a Ajustes
                </a>
              }
            >
              Para descargar falta tu cuenta de Soulseek.
            </Notice>
          )}
          <Options
            missing={missing}
            canDownload={canDownload}
            onStart={(options) => void startSync(options)}
          />
          <div>
            <p className="label mb-4">Cómo busca</p>
            <Passes passes={null} live={false} />
          </div>
        </div>
      )}

      <Log lines={log} live={running} />

      {lastBatch && !running && <LastBatch batch={lastBatch} />}
    </div>
  )
}
