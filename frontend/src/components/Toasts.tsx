// Avisos breves (descarga terminada, errores…) arriba a la derecha. Se van solos.

import { useApp } from '../state/context'
import { CloseIcon } from './ui'

const TONE = {
  ok: 'bg-ok',
  error: 'bg-bad',
  info: 'bg-signal',
}

export function Toasts() {
  const { toasts, dismiss } = useApp()
  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed top-16 right-5 z-50 flex w-[min(24rem,calc(100vw-2.5rem))] flex-col gap-2 sm:right-10"
    >
      {toasts.map((t) => (
        <div
          key={t.id}
          role={t.tone === 'error' ? 'alert' : 'status'}
          className="pointer-events-auto relative flex animate-rise items-start gap-3 overflow-hidden border border-line-strong bg-booth py-3 pr-2 pl-4 text-sm shadow-[0_20px_60px_-15px_rgb(0_0_0/0.9)]"
        >
          <span aria-hidden className={`absolute inset-y-0 left-0 w-[3px] ${TONE[t.tone]}`} />
          <p className="flex-1 leading-snug">{t.text}</p>
          <button
            type="button"
            className="btn-icon size-6 shrink-0"
            aria-label="Cerrar aviso"
            onClick={() => dismiss(t.id)}
          >
            <CloseIcon width={13} height={13} />
          </button>
        </div>
      ))}
    </div>
  )
}
