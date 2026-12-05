// Cliente tipado del puente de pywebview (window.pywebview.api).
//
// Cada método de Python devuelve {ok, data} o {ok: false, error}; aquí se convierte en una
// promesa que se resuelve con `data` o se rechaza con un BridgeError con el mensaje listo para
// mostrar.

import type {
  AppInfo,
  Batch,
  BridgeEvent,
  Overview,
  PlaylistInfo,
  SettingsValues,
  SettingsView,
  SyncOptions,
  SyncStatus,
} from './types'

export type Result<T> = { ok: true; data: T } | { ok: false; error: string }

export interface RawApi {
  get_overview(): Promise<Result<Overview>>
  import_playlist(path: string | null): Promise<Result<PlaylistInfo | null>>
  set_decision(
    key: string,
    path: string,
    decision: 'same' | 'different' | null,
  ): Promise<Result<null>>
  audio_url(path: string): Promise<Result<string>>
  reveal(path: string): Promise<Result<null>>
  recycle(path: string): Promise<Result<null>>
  open_music_dir(): Promise<Result<null>>
  open_in_spotify(key: string): Promise<Result<null>>
  start_sync(options: SyncOptions): Promise<Result<SyncStatus>>
  stop_sync(): Promise<Result<null>>
  sync_status(): Promise<Result<SyncStatus>>
  last_batch(): Promise<Result<Batch | null>>
  get_settings(): Promise<Result<SettingsView>>
  update_settings(changes: Partial<SettingsValues>): Promise<Result<SettingsView>>
  choose_music_dir(): Promise<Result<SettingsView | null>>
  set_account(user: string, password: string | null): Promise<Result<SettingsView>>
  open_external(url: string): Promise<Result<null>>
  open_data_dir(): Promise<Result<null>>
  app_info(): Promise<Result<AppInfo>>
}

declare global {
  interface Window {
    pywebview?: { api: RawApi }
  }
}

const EVENT_NAME = 'crate:event'

export class BridgeError extends Error {}

let rawApi: Promise<RawApi> | null = null

function waitForPywebview(timeoutMs: number): Promise<RawApi | null> {
  if (window.pywebview?.api) return Promise.resolve(window.pywebview.api)
  return new Promise((resolve) => {
    const timer = setTimeout(() => resolve(null), timeoutMs)
    window.addEventListener(
      'pywebviewready',
      () => {
        clearTimeout(timer)
        resolve(window.pywebview?.api ?? null)
      },
      { once: true },
    )
  })
}

async function loadApi(): Promise<RawApi> {
  const native = await waitForPywebview(import.meta.env.DEV ? 400 : 5000)
  if (native) return native
  if (import.meta.env.DEV || import.meta.env.MODE === 'test') {
    // Fuera de la app de escritorio (navegador en desarrollo): motor simulado.
    const { createMockApi } = await import('./mock')
    return createMockApi()
  }
  throw new BridgeError('No se encuentra el motor de la app. Abre Crate desde su acceso directo.')
}

export function setRawApi(api: RawApi | null): void {
  rawApi = api ? Promise.resolve(api) : null
}

async function call<T>(fn: (api: RawApi) => Promise<Result<T>>): Promise<T> {
  rawApi ??= loadApi()
  const api = await rawApi
  let result: Result<T>
  try {
    result = await fn(api)
  } catch (err) {
    console.error('Crate: fallo en la llamada al motor', err)
    const detail = err instanceof Error ? `${err.name}: ${err.message}` : String(err)
    throw new BridgeError(`La app no ha respondido (${detail.slice(0, 200)}). Inténtalo de nuevo.`)
  }
  if (!result || typeof result !== 'object' || !('ok' in result)) {
    throw new BridgeError('Respuesta inesperada del motor de la app.')
  }
  if (!result.ok) throw new BridgeError(result.error)
  return result.data
}

export const api = {
  overview: () => call((a) => a.get_overview()),
  importPlaylist: (path: string | null = null) => call((a) => a.import_playlist(path)),
  setDecision: (key: string, path: string, decision: 'same' | 'different' | null) =>
    call((a) => a.set_decision(key, path, decision)),
  audioUrl: (path: string) => call((a) => a.audio_url(path)),
  reveal: (path: string) => call((a) => a.reveal(path)),
  recycle: (path: string) => call((a) => a.recycle(path)),
  openMusicDir: () => call((a) => a.open_music_dir()),
  openInSpotify: (key: string) => call((a) => a.open_in_spotify(key)),
  startSync: (options: SyncOptions) => call((a) => a.start_sync(options)),
  stopSync: () => call((a) => a.stop_sync()),
  syncStatus: () => call((a) => a.sync_status()),
  lastBatch: () => call((a) => a.last_batch()),
  settings: () => call((a) => a.get_settings()),
  updateSettings: (changes: Partial<SettingsValues>) => call((a) => a.update_settings(changes)),
  chooseMusicDir: () => call((a) => a.choose_music_dir()),
  setAccount: (user: string, password: string | null) => call((a) => a.set_account(user, password)),
  openExternal: (url: string) => call((a) => a.open_external(url)),
  openDataDir: () => call((a) => a.open_data_dir()),
  appInfo: () => call((a) => a.app_info()),
}

export function errorText(err: unknown, fallback = 'Algo ha fallado.'): string {
  return err instanceof BridgeError ? err.message : fallback
}

export function onBridgeEvent(listener: (event: BridgeEvent) => void): () => void {
  const handler = (e: Event) => listener((e as CustomEvent<BridgeEvent>).detail)
  window.addEventListener(EVENT_NAME, handler)
  return () => window.removeEventListener(EVENT_NAME, handler)
}

export function emitBridgeEvent(event: BridgeEvent): void {
  window.dispatchEvent(new CustomEvent(EVENT_NAME, { detail: event }))
}
