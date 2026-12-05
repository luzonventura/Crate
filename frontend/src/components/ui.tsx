// Piezas pequeñas compartidas.

import type { ReactNode, SVGProps } from 'react'

import { api } from '../api/bridge'
import type { TrackStatus } from '../api/types'
import { STATUS } from '../lib/format'

/**
 * La marca de Crate: el anillo abierto de la familia (el mismo que Wave) con una flecha hacia
 * abajo en el centro (descargar). Es el mismo trazo que el icono de la app
 * (backend/scripts/make_icon.py), sin el fondo.
 */
export function Logo({ className = '' }: { className?: string }) {
  return (
    <svg viewBox="40 40 176 176" aria-hidden className={className}>
      <g fill="none" stroke="var(--color-signal)" strokeLinecap="round" strokeLinejoin="round">
        <path d="M 198.91 115.50 A 72 72 0 1 1 140.50 57.09" strokeWidth="26" />
        <path d="M 128 98 V 156 M 103 131 L 128 156 L 153 131" strokeWidth="22" />
      </g>
    </svg>
  )
}

/** Un piloto: el LED y su rótulo, sin cápsula alrededor. */
export function StatusLed({ status, live = false }: { status: TrackStatus; live?: boolean }) {
  const meta = STATUS[status]
  return (
    <span
      title={meta.hint}
      className={`inline-flex items-center gap-1.5 font-mono text-[0.65rem] font-medium tracking-[0.14em] whitespace-nowrap uppercase ${meta.text}`}
    >
      <span
        aria-hidden
        className={`size-1.5 shrink-0 rounded-full ${meta.tone} ${live ? 'animate-pulse-dot' : ''}`}
      />
      {meta.label}
    </span>
  )
}

/** Enlace que se abre en el navegador del sistema (nunca dentro de la ventana de la app). */
export function ExternalLink({
  url,
  children,
  className = '',
}: {
  url: string
  children: ReactNode
  className?: string
}) {
  return (
    <a
      href={url}
      className={className}
      rel="noreferrer noopener"
      onClick={(e) => {
        e.preventDefault()
        void api.openExternal(url)
      }}
    >
      {children}
    </a>
  )
}

export function Notice({
  tone = 'info',
  children,
  action,
}: {
  tone?: 'info' | 'error' | 'warn'
  children: ReactNode
  action?: ReactNode
}) {
  const colors = {
    info: 'border-l-signal text-chalk',
    warn: 'border-l-warn text-warn',
    error: 'border-l-bad text-bad',
  }[tone]
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={`flex flex-wrap items-center justify-between gap-3 border border-l-2 border-line bg-booth px-4 py-3 text-sm ${colors}`}
    >
      <div>{children}</div>
      {action}
    </div>
  )
}

export function Spinner({ label = 'Cargando' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 py-10 text-fog">
      <span className="relative h-px w-24 overflow-hidden bg-line-strong">
        <span className="absolute inset-y-0 w-1/4 animate-scan bg-signal" />
      </span>
      <span className="label">{label}</span>
    </div>
  )
}

/** Barras de ecualizador: algo suena o se está descargando. */
export function Eq({ className = '' }: { className?: string }) {
  return (
    <span aria-hidden className={`inline-flex h-3 items-end gap-[2px] ${className}`}>
      {[0, 180, 90].map((delay) => (
        <span
          key={delay}
          className="h-full w-[2px] origin-bottom animate-eq bg-current"
          style={{ animationDelay: `${delay}ms` }}
        />
      ))}
    </span>
  )
}

// --- Iconos (trazo de 1.6 px, como el resto de la interfaz) ------------------------------------

type IconProps = SVGProps<SVGSVGElement>

function Icon({ children, ...props }: IconProps & { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width="16"
      height="16"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
      {...props}
    >
      {children}
    </svg>
  )
}

export const PlayIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="M7 4.5v15l12-7.5z" fill="currentColor" stroke="none" />
  </Icon>
)
export const PauseIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="M8 5v14M16 5v14" strokeWidth="2.6" />
  </Icon>
)
export const FolderIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="M3.5 6.5a1.5 1.5 0 0 1 1.5-1.5h4l2 2h8a1.5 1.5 0 0 1 1.5 1.5v9A1.5 1.5 0 0 1 19 19H5a1.5 1.5 0 0 1-1.5-1.5z" />
  </Icon>
)
export const TrashIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 12.5h9l1-12.5" />
  </Icon>
)
export const LinkIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="M14 4.5h5.5V10M19.5 4.5 11 13M18 14v4.5a1 1 0 0 1-1 1H5.5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1H10" />
  </Icon>
)
export const ChevronIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="m8 10 4 4 4-4" />
  </Icon>
)
export const SearchIcon = (p: IconProps) => (
  <Icon {...p}>
    <circle cx="10.5" cy="10.5" r="6" />
    <path d="m15 15 5 5" />
  </Icon>
)
export const CloseIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="M6 6l12 12M18 6 6 18" />
  </Icon>
)
export const CheckIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="m5 12.5 4.5 4.5L19 7.5" />
  </Icon>
)
export const DownloadIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="M12 4v11M7 10.5l5 5 5-5M5 19.5h14" />
  </Icon>
)
