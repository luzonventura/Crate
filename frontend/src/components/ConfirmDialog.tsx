// Ventana de confirmación con la estética de la app (en lugar del confirm() del sistema).
//
// Es un <dialog> modal: el resto queda inerte, Esc la cierra y pulsar fuera también. El foco
// empieza en «Cancelar», la opción segura.

import { useEffect, useRef, type ReactNode } from 'react'

export function ConfirmDialog({
  open,
  kicker,
  title,
  subject,
  children,
  confirmLabel,
  busy = false,
  tone = 'danger',
  onConfirm,
  onClose,
}: {
  open: boolean
  kicker: string
  title: string
  subject?: string
  children?: ReactNode
  confirmLabel: string
  busy?: boolean
  tone?: 'danger' | 'neutral'
  onConfirm(): void
  onClose(): void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const cancel = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    const el = dialog.current
    if (!el) return
    if (open && !el.open) {
      el.showModal()
      cancel.current?.focus()
    } else if (!open && el.open) el.close()
  }, [open])

  const danger = tone === 'danger'
  return (
    // El clic en el fondo es un atajo de ratón; con teclado, Esc hace lo mismo (onCancel).
    // eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-noninteractive-element-interactions
    <dialog
      ref={dialog}
      aria-labelledby="confirm-title"
      onCancel={(e) => {
        e.preventDefault()
        if (!busy) onClose()
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget && !busy) onClose()
      }}
      className="m-auto w-[min(30rem,calc(100vw-2rem))] max-w-none overflow-visible border-0 bg-transparent p-0 text-chalk backdrop:bg-ink/75"
    >
      {open && (
        <div className="relative animate-rise border border-line-strong bg-booth shadow-[0_40px_120px_-20px_rgb(0_0_0/0.9)]">
          <span
            aria-hidden
            className={`absolute inset-x-0 top-0 h-[3px] ${danger ? 'bg-bad' : 'bg-signal'}`}
          />
          <div className="hatch border-b border-line px-6 pt-6 pb-5 sm:px-7">
            <p className="label flex items-center gap-2">
              <span
                aria-hidden
                className={`size-1.5 rounded-full ${danger ? 'bg-bad' : 'bg-signal'}`}
              />
              {kicker}
            </p>
            <h2 id="confirm-title" className="display mt-4 text-[clamp(2rem,6vw,2.75rem)]">
              {title}
            </h2>
            {subject && (
              <p className="voice mt-2 truncate text-xl text-chalk/85" title={subject}>
                {subject}
              </p>
            )}
          </div>
          {children && (
            <div className="px-6 py-5 text-sm leading-relaxed text-fog sm:px-7">{children}</div>
          )}
          <div className="flex flex-wrap items-center justify-end gap-3 border-t border-line px-6 py-4 sm:px-7">
            <button
              ref={cancel}
              type="button"
              className="btn-ghost"
              disabled={busy}
              onClick={onClose}
            >
              Cancelar
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={onConfirm}
              className={
                danger
                  ? 'btn border-bad bg-bad text-ink hover:border-chalk hover:bg-chalk'
                  : 'btn-primary'
              }
            >
              {confirmLabel}
            </button>
          </div>
        </div>
      )}
    </dialog>
  )
}
