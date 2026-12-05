import { useEffect, useState, type ReactNode } from 'react'

import { api } from '../api/bridge'
import type { AppInfo } from '../api/types'
import { href, type Route } from '../lib/router'
import { useApp } from '../state/context'
import { Logo } from './ui'

/** Mientras hay una descarga en marcha, la cabecera lo dice desde cualquier pantalla. */
function SyncChip() {
  const { progress } = useApp()
  if (!progress?.running) return null
  const pass = progress.passes.find((p) => p.status === 'running')
  const text = progress.check_only
    ? 'Revisando'
    : pass
      ? `${pass.label} · ${pass.done}/${pass.total}`
      : 'Preparando'
  return (
    <a
      href={href({ name: 'sync' })}
      className="label hidden items-center gap-2.5 !text-chalk md:inline-flex"
    >
      <span className="led size-1.5 animate-pulse-dot rounded-full bg-signal" />
      <span className="text-signal">En marcha</span>
      <span aria-hidden className="h-3 w-px bg-line-strong" />
      <span className="timecode">{text}</span>
    </a>
  )
}

export function Shell({ route, children }: { route: Route; children: ReactNode }) {
  const [info, setInfo] = useState<AppInfo | null>(null)
  const { progress } = useApp()
  useEffect(() => {
    api.appInfo().then(setInfo, () => {})
  }, [])

  const navItem = (target: Route, text: string, live = false) => {
    const current = route.name === target.name
    return (
      <a
        href={href(target)}
        aria-current={current ? 'page' : undefined}
        className={`group relative flex h-full items-center gap-2 px-4 font-mono text-[0.7rem] tracking-[0.14em] uppercase transition-colors ${
          current ? 'text-chalk' : 'text-fog hover:text-chalk'
        }`}
      >
        {text}
        {live && (
          <span aria-hidden className="led size-1.5 animate-pulse-dot rounded-full bg-signal" />
        )}
        <span
          aria-hidden
          className={`absolute inset-x-4 -bottom-px h-px origin-left bg-signal transition-transform duration-500 ease-[var(--ease-out-expo)] ${
            current ? 'scale-x-100' : 'scale-x-0 group-hover:scale-x-100'
          }`}
        />
      </a>
    )
  }

  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-4 focus:left-4 focus:z-50 focus:bg-signal focus:px-4 focus:py-2 focus:text-ink"
      >
        Saltar al contenido
      </a>
      <header className="sticky top-0 z-40 border-b border-line bg-ink [view-transition-name:site-header]">
        <div className="mx-auto flex h-12 max-w-[1400px] items-stretch justify-between gap-6 px-5 sm:px-10">
          <a href="#/" className="group flex items-center gap-2.5" aria-label="Crate, biblioteca">
            <Logo className="size-5 transition-transform duration-700 ease-[var(--ease-out-expo)] group-hover:translate-y-0.5" />
            <span className="display text-[1.35rem] leading-none">
              Crate<span className="text-signal">.</span>
            </span>
          </a>
          <div className="flex items-center gap-6">
            <SyncChip />
            <nav aria-label="Principal" className="flex h-full items-stretch">
              {navItem({ name: 'library' }, 'Biblioteca')}
              {navItem({ name: 'sync' }, 'Descargar', Boolean(progress?.running))}
              {navItem({ name: 'settings' }, 'Ajustes')}
            </nav>
          </div>
        </div>
      </header>

      <main id="main" className="mx-auto w-full max-w-[1400px] flex-1 px-5 py-10 sm:px-10 sm:py-12">
        {children}
      </main>

      <footer className="mx-auto w-full max-w-[1400px] px-5 pb-24 sm:px-10">
        <div className="flex flex-col gap-3 border-t border-line pt-5 text-xs text-fog/80 sm:flex-row sm:items-start sm:justify-between">
          <p className="max-w-3xl leading-relaxed">
            Herramienta de uso personal. Descarga solo música que tengas derecho a tener.
          </p>
          {info && <p className="label shrink-0">Crate · v{info.version}</p>}
        </div>
      </footer>
    </div>
  )
}
