import { createContext, useContext } from 'react'

import type { Batch, Overview, Progress, SettingsView, SyncOptions } from '../api/types'

export interface NowPlaying {
  path: string
  title: string
  subtitle: string
}

export interface Toast {
  id: number
  tone: 'ok' | 'error' | 'info'
  text: string
}

export interface AppState {
  overview: Overview | null
  overviewError: string | null
  /** Vuelve a leer la playlist y tu carpeta (tras una descarga, al importar, al borrar…). */
  reload(): Promise<void>

  /** Nombre de la playlist que se está importando (sale el «Importando…»), o null. */
  importing: string | null
  /** Abre el diálogo, importa la playlist elegida y avisa del resultado. */
  importPlaylist(): Promise<void>

  settings: SettingsView | null
  setSettings(view: SettingsView): void

  progress: Progress | null
  log: string[]
  lastBatch: Batch | null
  startSync(options: SyncOptions): Promise<boolean>
  stopSync(): Promise<void>

  playing: NowPlaying | null
  play(item: NowPlaying | null): void

  toasts: Toast[]
  notify(text: string, tone?: Toast['tone']): void
  dismiss(id: number): void
}

export const AppContext = createContext<AppState | null>(null)

export function useApp(): AppState {
  const value = useContext(AppContext)
  if (!value) throw new Error('useApp fuera de <AppProvider>')
  return value
}
