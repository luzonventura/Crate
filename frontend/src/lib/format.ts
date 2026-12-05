import type { TrackStatus } from '../api/types'

/** 245 → «4:05». */
export function duration(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds) || seconds < 0) return '–:––'
  const s = Math.round(seconds)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

/** Bytes en la unidad que se lee mejor: «812 MB», «24,3 GB». */
export function size(bytes: number): string {
  if (!bytes) return '0 MB'
  const gb = bytes / 1024 ** 3
  if (gb >= 1) return `${gb.toLocaleString('es-ES', { maximumFractionDigits: 1 })} GB`
  return `${Math.max(1, Math.round(bytes / 1024 ** 2))} MB`
}

/** «2026-12-03 01:12» → «3 dic 2026, 01:12». */
export function date(value: string | null | undefined): string {
  if (!value) return ''
  const match = /^(\d{4})-(\d{2})-(\d{2})(?: (\d{2}:\d{2}))?/.exec(value)
  if (!match) return value
  const [, y, m, d, time] = match
  const month = new Date(Number(y), Number(m) - 1, 1).toLocaleString('es-ES', { month: 'short' })
  return `${Number(d)} ${month.replace('.', '')} ${y}${time ? `, ${time}` : ''}`
}

export function plural(n: number, one: string, many: string): string {
  return `${n.toLocaleString('es-ES')} ${n === 1 ? one : many}`
}

/** «C:\Users\dj\Music\Tech-House» → «Music\Tech-House» (lo que identifica la carpeta). */
export function shortPath(path: string, parts = 2): string {
  const pieces = path.split(/[\\/]/).filter(Boolean)
  return pieces.length <= parts ? path : `…\\${pieces.slice(-parts).join('\\')}`
}

export interface StatusMeta {
  label: string
  /** Para quien no sabe qué significa: una frase. */
  hint: string
  /** Color del LED y de la barra (clase de Tailwind). */
  tone: string
  text: string
}

/** El vocabulario de estados, el mismo en toda la app. */
export const STATUS: Record<TrackStatus, StatusMeta> = {
  extended: {
    label: 'Extended',
    hint: 'Descargada en su versión Extended.',
    tone: 'bg-signal',
    text: 'text-signal',
  },
  longer: {
    label: 'Más larga',
    hint: 'Una versión más larga que la de Spotify, aunque no se llame Extended.',
    tone: 'bg-orchid',
    text: 'text-orchid',
  },
  original: {
    label: 'Original',
    hint: 'La misma versión que en Spotify: no había una más larga.',
    tone: 'bg-paper',
    text: 'text-chalk',
  },
  mp3: {
    label: 'MP3 320',
    hint: 'No existe en WAV, FLAC ni AIFF: está en MP3 de 320 kbps.',
    tone: 'bg-warn',
    text: 'text-warn',
  },
  owned: {
    label: 'Ya la tenías',
    hint: 'Estaba en tu carpeta antes de que Crate la buscara.',
    tone: 'bg-fog',
    text: 'text-fog',
  },
  missing: {
    label: 'Falta',
    hint: 'Todavía no se ha encontrado.',
    tone: 'bg-bad',
    text: 'text-bad',
  },
}

export const STATUS_ORDER: TrackStatus[] = [
  'extended',
  'longer',
  'original',
  'mp3',
  'owned',
  'missing',
]

/** Para buscar sin tildes ni mayúsculas. */
export function fold(text: string): string {
  return text
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
}
