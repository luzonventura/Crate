import { useSyncExternalStore } from 'react'

export type Route = { name: 'library' } | { name: 'sync' } | { name: 'settings' }

export function parseRoute(hash: string): Route {
  const path = hash.replace(/^#/, '')
  if (path === '/sync') return { name: 'sync' }
  if (path === '/settings') return { name: 'settings' }
  return { name: 'library' }
}

export function href(route: Route): string {
  if (route.name === 'sync') return '#/sync'
  if (route.name === 'settings') return '#/settings'
  return '#/'
}

type TransitionDocument = Document & {
  startViewTransition?: (update: () => Promise<void>) => {
    ready: Promise<void>
    finished: Promise<void>
  }
}

/**
 * Cambia de pantalla con una View Transition (WebView2) si está disponible y no se ha pedido
 * reducir el movimiento. La captura «nueva» se toma cuando React ya ha pintado la ruta.
 */
function withTransition(update: () => void): void {
  const doc = document as TransitionDocument
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
  if (!doc.startViewTransition || reduced) {
    update()
    return
  }
  const transition = doc.startViewTransition(
    () =>
      new Promise<void>((resolve) => {
        let settled = false
        const done = () => {
          if (settled) return
          settled = true
          window.removeEventListener('hashchange', done)
          requestAnimationFrame(() => resolve())
          setTimeout(resolve, 60)
        }
        window.addEventListener('hashchange', done)
        update()
        setTimeout(done, 250)
      }),
  )
  transition.ready.catch(() => {})
  transition.finished.catch(() => {})
}

export function navigate(route: Route): void {
  const next = href(route)
  if (window.location.hash === next) return
  withTransition(() => {
    window.location.hash = next
  })
}

/** Los enlaces internos (`#/…`) también navegan con transición. */
export function interceptLinks(): () => void {
  const onClick = (e: MouseEvent) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) {
      return
    }
    const anchor = (e.target as Element | null)?.closest?.('a[href^="#/"]')
    if (!anchor) return
    e.preventDefault()
    navigate(parseRoute(anchor.getAttribute('href') ?? '#/'))
  }
  document.addEventListener('click', onClick)
  return () => document.removeEventListener('click', onClick)
}

function subscribe(callback: () => void) {
  window.addEventListener('hashchange', callback)
  return () => window.removeEventListener('hashchange', callback)
}

export function useRoute(): Route {
  const hash = useSyncExternalStore(subscribe, () => window.location.hash)
  return parseRoute(hash)
}
