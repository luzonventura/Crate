import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'

import { api, errorText, onBridgeEvent } from '../api/bridge'
import type { Batch, Overview, Progress, SettingsView, SyncOptions } from '../api/types'
import { plural } from '../lib/format'
import { AppContext, type AppState, type NowPlaying, type Toast } from './context'

const LOG_LINES = 400
const MIN_IMPORT_MS = 900

export function AppProvider({ children }: { children: ReactNode }) {
  const [overview, setOverview] = useState<Overview | null>(null)
  const [overviewError, setOverviewError] = useState<string | null>(null)
  const [settings, setSettings] = useState<SettingsView | null>(null)
  const [progress, setProgress] = useState<Progress | null>(null)
  const [log, setLog] = useState<string[]>([])
  const [lastBatch, setLastBatch] = useState<Batch | null>(null)
  const [playing, setPlaying] = useState<NowPlaying | null>(null)
  const [toasts, setToasts] = useState<Toast[]>([])
  const nextToast = useRef(1)
  const [importing, setImporting] = useState<string | null>(null)
  const importStarted = useRef(0)

  const startImport = useCallback((name: string) => {
    importStarted.current = Date.now()
    setImporting(name)
  }, [])

  // Se queda al menos un momento: si la importación es casi instantánea, que no sea un parpadeo.
  const finishImport = useCallback(() => {
    const wait = Math.max(0, MIN_IMPORT_MS - (Date.now() - importStarted.current))
    setTimeout(() => setImporting(null), wait)
  }, [])

  const notify = useCallback((text: string, tone: Toast['tone'] = 'info') => {
    const id = nextToast.current++
    setToasts((all) => [...all.slice(-2), { id, tone, text }])
    setTimeout(() => setToasts((all) => all.filter((t) => t.id !== id)), 6000)
  }, [])

  const dismiss = useCallback((id: number) => {
    setToasts((all) => all.filter((t) => t.id !== id))
  }, [])

  const reload = useCallback(async () => {
    try {
      setOverview(await api.overview())
      setOverviewError(null)
    } catch (err) {
      setOverviewError(errorText(err, 'No se ha podido leer tu playlist.'))
    }
  }, [])

  useEffect(() => {
    api
      .overview()
      .then(setOverview, (err) =>
        setOverviewError(errorText(err, 'No se ha podido leer tu playlist.')),
      )
    api.settings().then(setSettings, () => {})
    api.lastBatch().then(setLastBatch, () => {})
    // Si la ventana se recarga a mitad de una descarga, se recoge su estado.
    api.syncStatus().then(
      (s) => {
        setProgress(s.progress)
        setLog(s.log)
      },
      () => {},
    )
  }, [])

  useEffect(
    () =>
      onBridgeEvent((event) => {
        switch (event.type) {
          case 'sync':
            setProgress(event.progress)
            if (event.lines.length) setLog((all) => [...all, ...event.lines].slice(-LOG_LINES))
            break
          case 'sync_finished':
            setProgress((p) => (p ? { ...p, running: false, phase: 'idle' } : p))
            void reload()
            if (event.error) {
              notify(event.error, 'error')
            } else if (event.batch) {
              setLastBatch(event.batch)
              const got = event.batch.downloaded.length
              notify(
                event.batch.status === 'stopped'
                  ? `Descarga parada. ${plural(got, 'track descargado', 'tracks descargados')}.`
                  : `Descarga terminada: ${plural(got, 'track nuevo', 'tracks nuevos')}.`,
                'ok',
              )
            } else if (event.check_only) {
              notify('Revisión hecha: tu biblioteca está al día.', 'ok')
            }
            break
          case 'importing':
            startImport(event.name)
            break
          case 'playlist_imported':
            // Al soltar el archivo encima de la ventana.
            void reload().finally(finishImport)
            notify(
              `Playlist «${event.playlist.name}» importada: ${plural(event.playlist.tracks, 'track', 'tracks')}.`,
              'ok',
            )
            break
          case 'error':
            finishImport()
            notify(event.error, 'error')
            break
        }
      }),
    [notify, reload, startImport, finishImport],
  )

  const importPlaylist = useCallback(async () => {
    try {
      const info = await api.importPlaylist()
      if (info) {
        await reload()
        notify(
          `Playlist «${info.name}» importada: ${plural(info.tracks, 'track', 'tracks')}.`,
          'ok',
        )
      }
    } catch (err) {
      notify(errorText(err), 'error')
    } finally {
      finishImport()
    }
  }, [notify, reload, finishImport])

  const startSync = useCallback(
    async (options: SyncOptions) => {
      try {
        const status = await api.startSync(options)
        setProgress(status.progress)
        setLog(status.log)
        return true
      } catch (err) {
        notify(errorText(err, 'No se ha podido empezar la descarga.'), 'error')
        return false
      }
    },
    [notify],
  )

  const stopSync = useCallback(async () => {
    try {
      await api.stopSync()
      notify('Parando… lo ya descargado se queda.')
    } catch (err) {
      notify(errorText(err), 'error')
    }
  }, [notify])

  const value = useMemo<AppState>(
    () => ({
      overview,
      overviewError,
      reload,
      importing,
      importPlaylist,
      settings,
      setSettings,
      progress,
      log,
      lastBatch,
      startSync,
      stopSync,
      playing,
      play: setPlaying,
      toasts,
      notify,
      dismiss,
    }),
    [
      overview,
      overviewError,
      reload,
      importing,
      importPlaylist,
      settings,
      progress,
      log,
      lastBatch,
      startSync,
      stopSync,
      playing,
      toasts,
      notify,
      dismiss,
    ],
  )

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}
