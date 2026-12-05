// Motor simulado para desarrollar la interfaz en el navegador y para los tests.
// Imita las respuestas y los eventos del motor de Python, incluida una descarga completa.
//
// En el navegador, `?fresh` en la URL arranca sin nada configurado (primeros pasos).

import type { RawApi, Result } from './bridge'
import { emitBridgeEvent } from './bridge'
import type {
  Batch,
  BatchItem,
  FileCopy,
  Overview,
  PassState,
  PlaylistInfo,
  Progress,
  SettingsValues,
  SettingsView,
  SyncOptions,
  TrackItem,
  TrackStatus,
} from './types'

const ok = <T>(data: T): Result<T> => ({ ok: true, data })
const fail = <T>(error: string): Result<T> => ({ ok: false, error })

const SAMPLE: [string, string, string, number][] = [
  // artistas, título (como en Spotify), estado, duración en s
  ['John Summit, Hayla', 'Where You Are', 'extended', 191],
  ['Fisher', 'Losing It', 'extended', 245],
  ['Chris Lake, Sammy Virji', 'Summertime Blues', 'longer', 176],
  ['Dom Dolla', 'Saving Up', 'extended', 172],
  ['Mau P', 'Drugs From Amsterdam', 'extended', 156],
  ['Cloonee', 'Sun Goes Down - Radio Edit', 'longer', 154],
  ['Max Dean, Luke Dean', 'Gets Like That', 'original', 362],
  ['Joey Harmless', 'So Shady', 'mp3', 201],
  ['Cris Ocana', 'Brasuca Vibes', 'missing', 214],
  ['Marian (BR)', 'Fuego Lento', 'missing', 199],
  ['Biscits', 'Do It', 'extended', 188],
  ['Wade', 'Kraken', 'original', 371],
  ['Michael Bibi', 'Different Side', 'owned', 403],
  ['Vintage Culture, Tom Breu', 'Weekend Love - Extended Mix', 'extended', 312],
  ['ACRAZE', 'Do It To It - Club Mix', 'longer', 189],
  ['Hugel', 'Morenita', 'mp3', 166],
  ['Mochakk', 'Jealous', 'extended', 197],
  ['Kyle Walker', 'Sunday Funday', 'missing', 182],
  ['Prunk', 'Get Down', 'original', 334],
  ['Ranger Trucco', 'Mind Of Mine', 'extended', 211],
  ['Discip', 'Doing It', 'owned', 359],
  ['Kevin McKay, Jamie Jones', 'Keep On', 'extended', 225],
  ['Riordan', 'Something Special', 'longer', 174],
  ['San Pacho', 'Alright', 'missing', 205],
  ['Josh Baker', 'Moving On', 'extended', 241],
  ['Anotr, Abel Balder', 'Relax My Eyes', 'original', 395],
  ['Wh0', 'Hearing Voices', 'mp3', 210],
  ['Eli Brown', 'Diamonds', 'extended', 203],
  ['Rossi.', 'Ce Soir', 'missing', 236],
  ['Ewan McVicar', 'Tell Me Something Good', 'extended', 186],
  ['Malóne', 'Don’t Stop - Ben Sterling Remix', 'longer', 222],
  ['Classmatic', 'Shake It', 'extended', 199],
  ['Obskür', 'Dreamin', 'owned', 342],
  ['Hot Since 82', 'Buggin', 'missing', 248],
  ['Gorgon City, Rebeka', 'Ladder', 'extended', 179],
  ['Notre Dame', 'Yeah Yeah', 'original', 300],
]

const FAILURES = [
  'Extended: no se ha encontrado ninguna versión Extended.',
  'Más larga: las que hay duran lo mismo que la de Spotify.',
  'Original: los que lo tienen no han contestado a tiempo (cola llena).',
]

function splitTitle(raw: string): { title: string; remix: string; version: string } {
  const [title, suffix = ''] = raw.split(' - ')
  const isRemix = /remix|rework|edit$/i.test(suffix) && !/radio edit/i.test(suffix)
  return { title, remix: isRemix ? suffix : '', version: isRemix ? '' : suffix }
}

function mixFor(status: string, remix: string, version: string): string {
  if (status === 'extended') return remix ? remix.replace(/(\w+)$/, 'Extended $1') : 'Extended Mix'
  if (status === 'longer') return remix || (version === 'Club Mix' ? 'Club Mix' : 'Original Mix')
  return remix || version || 'Original Mix'
}

const QUALITY: Record<string, string> = {
  extended: 'WAV 24-bit 44.1 kHz (de FLAC)',
  longer: 'WAV 16-bit 44.1 kHz',
  original: 'WAV 24-bit 48 kHz (de AIFF)',
  mp3: 'MP3 320 kbps',
}

function buildTracks(musicDir: string): TrackItem[] {
  return SAMPLE.map(([artists, raw, status, duration], position) => {
    const { title, remix, version } = splitTitle(raw)
    const mix = mixFor(status, remix, version)
    const display = `${artists} - ${raw}`
    const ext = status === 'mp3' ? 'mp3' : 'wav'
    const fileDuration = status === 'extended' || status === 'longer' ? duration + 74 : duration
    const name = `${artists} - ${title} (${mix}).${ext}`
    const downloaded = status !== 'owned' && status !== 'missing'
    const copies: FileCopy[] =
      status === 'owned'
        ? [copy(musicDir, `${artists.split(',')[0]} - ${title}.mp3`, duration, 'sure')]
        : position === 4
          ? [copy(musicDir, `${title}.mp3`, duration, 'possible')]
          : position === 1
            ? [copy(musicDir, `Fisher - Losing It (Original Mix).mp3`, 236, 'sure')]
            : []
    return {
      key: `spotify:track:${String(position).padStart(22, 'x')}`,
      spotify_uri: `spotify:track:${String(position).padStart(22, 'x')}`,
      display,
      artist: artists.split(', ')[0],
      artists,
      title,
      remix,
      spotify_version: version,
      album: title,
      label: position % 3 ? 'Defected' : 'Hellbent',
      year: String(2022 + (position % 4)),
      added: `2025-${String((position % 12) + 1).padStart(2, '0')}-14`,
      bpm: 124 + (position % 7),
      duration,
      position,
      status: status as TrackStatus,
      mix: downloaded ? mix : remix || version,
      download: downloaded
        ? {
            path: `${musicDir}\\${name}`,
            name,
            mix,
            quality: QUALITY[status],
            duration: fileDuration,
            size: ext === 'mp3' ? fileDuration * 40_000 : fileDuration * 264_600,
            date: '2026-12-03 01:12',
            source_name: `${title} (${mix}).flac`,
            in_music_dir: true,
          }
        : null,
      copies,
      failures: status === 'missing' ? FAILURES : [],
      fresh: position < 6 && downloaded,
    }
  })
}

function copy(dir: string, name: string, duration: number, level: FileCopy['level']): FileCopy {
  return {
    path: `${dir}\\${name}`,
    name,
    relative: name,
    ext: name.split('.').pop() ?? '',
    duration,
    kbps: 320,
    size: duration * 40_000,
    level,
  }
}

const DEFAULTS: SettingsValues = {
  music_dir: '',
  soulseek_user: '',
  mp3_fallback: true,
  retry_mp3_as_wav: false,
  concurrent_downloads: 2,
  queue_wait_s: 180,
  short_margin_s: 15,
  longer_extra_s: 20,
  longer_window_s: 150,
}

const PASSES: Omit<PassState, 'status' | 'total' | 'done' | 'found'>[] = [
  { mode: 'by_name', label: 'Extended', detail: 'La versión Extended, buscada por su nombre' },
  {
    mode: 'by_length',
    label: 'Más larga',
    detail: 'Cualquier versión más larga que la de Spotify',
  },
  { mode: 'original', label: 'Original', detail: 'La misma versión que en Spotify' },
  { mode: 'mp3', label: 'MP3 320', detail: 'Lo que no existe sin pérdida, en MP3 de 320 kbps' },
]

function idle(): Progress {
  return {
    running: false,
    phase: 'idle',
    message: '',
    check_only: false,
    started: null,
    searched: 0,
    downloaded: 0,
    current: null,
    current_state: null,
    passes: [],
  }
}

/** Un WAV corto (un acorde que se apaga) para probar el reproductor en el navegador. */
function toneUrl(seed: number): string {
  const rate = 22050
  const seconds = 4
  const n = rate * seconds
  const buffer = new ArrayBuffer(44 + n * 2)
  const view = new DataView(buffer)
  const text = (offset: number, s: string) =>
    [...s].forEach((c, i) => view.setUint8(offset + i, c.charCodeAt(0)))
  text(0, 'RIFF')
  view.setUint32(4, 36 + n * 2, true)
  text(8, 'WAVEfmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true)
  view.setUint16(22, 1, true)
  view.setUint32(24, rate, true)
  view.setUint32(28, rate * 2, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  text(36, 'data')
  view.setUint32(40, n * 2, true)
  const base = 110 * 2 ** ((seed % 12) / 12)
  for (let i = 0; i < n; i++) {
    const t = i / rate
    const beat = t % 0.5
    const kick = Math.sin(2 * Math.PI * 55 * beat * (1 - beat)) * Math.exp(-beat * 14)
    const pad = [1, 1.25, 1.5].reduce((s, m) => s + Math.sin(2 * Math.PI * base * m * t), 0) / 3
    const sample = 0.55 * kick + 0.25 * pad * Math.exp(-t * 0.4)
    view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, sample)) * 0x7fff, true)
  }
  return URL.createObjectURL(new Blob([buffer], { type: 'audio/wav' }))
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

export interface MockOptions {
  /** Sin playlist, carpeta ni cuenta: la app enseña los primeros pasos. */
  fresh?: boolean
  /** Milisegundos por paso de la descarga simulada (en los tests, casi cero). */
  tick?: number
}

export function createMockApi(options: MockOptions = {}): RawApi {
  const fresh =
    options.fresh ?? (typeof window !== 'undefined' && window.location.search.includes('fresh'))
  const tick = options.tick ?? (import.meta.env.MODE === 'test' ? 1 : 260)
  const musicDir = 'C:\\Users\\dj\\Music\\Tech-House'

  let settings: SettingsValues = fresh
    ? { ...DEFAULTS }
    : { ...DEFAULTS, music_dir: musicDir, soulseek_user: 'crate_dj' }
  let hasPassword = !fresh
  let playlist: PlaylistInfo | null = fresh
    ? null
    : { name: 'Tech House', imported_at: '2026-11-28 19:40', tracks: SAMPLE.length }
  let tracks = fresh ? [] : buildTracks(musicDir)
  let progress = idle()
  let log: string[] = []
  let stopRequested = false
  let lastBatch: Batch | null = fresh
    ? null
    : {
        started: '2026-12-03 00:41',
        finished: '2026-12-03 01:58',
        status: 'done',
        searched: 12,
        downloaded: tracks
          .filter((t) => t.fresh)
          .map((t) => ({
            key: t.key,
            name: t.download?.name.replace(/\.\w+$/, '') ?? t.display,
            category: t.status === 'mp3' ? 'original' : (t.status as BatchItem['category']),
            is_mp3: t.status === 'mp3',
            quality: t.download?.quality ?? '',
            replaced_mp3: false,
            reason: '',
            attempts: [],
          })),
        missing: tracks
          .filter((t) => t.status === 'missing')
          .map((t) => ({
            key: t.key,
            name: t.display,
            category: null,
            is_mp3: false,
            quality: '',
            replaced_mp3: false,
            reason: 'Los que lo tienen no han contestado a tiempo (cola llena).',
            attempts: FAILURES,
          })),
      }

  const view = (): SettingsView => ({
    values: { ...settings },
    has_password: hasPassword,
    music_dir_exists: Boolean(settings.music_dir),
    defaults: { ...DEFAULTS },
  })

  const overview = (): Overview => {
    const counts = { extended: 0, longer: 0, original: 0, mp3: 0, owned: 0, missing: 0 }
    for (const t of tracks) counts[t.status]++
    return {
      playlist,
      music_dir: settings.music_dir,
      music_dir_exists: Boolean(settings.music_dir),
      tracks: structuredClone(tracks),
      counts,
      total: tracks.length,
      bytes: tracks.reduce((s, t) => s + (t.download?.size ?? 0), 0),
    }
  }

  const say = (line: string, extra: Partial<Progress> = {}) => {
    progress = { ...progress, ...extra, message: line }
    log = [...log, line].slice(-400)
    emitBridgeEvent({ type: 'sync', progress: structuredClone(progress), lines: [line] })
  }

  async function runSync(opts: SyncOptions) {
    const missing = tracks.filter((t) => t.status === 'missing' || t.status === 'mp3')
    const pending = opts.limit
      ? opts.from_end
        ? missing.slice(-opts.limit)
        : missing.slice(0, opts.limit)
      : missing
    say(`Playlist: ${tracks.length} tracks.`, { phase: 'preparing' })
    await sleep(tick * 2)
    say(`Revisando tu carpeta de música: ${settings.music_dir}`, { phase: 'scanning' })
    await sleep(tick * 3)
    const have = tracks.length - tracks.filter((t) => t.status === 'missing').length
    say(`Ya tienes ${have} de ${tracks.length}. Por buscar: ${pending.length}.`)
    if (opts.check_only) {
      progress = { ...progress, running: false, phase: 'idle' }
      say('Revisión hecha. No se ha descargado nada.')
      emitBridgeEvent({ type: 'sync_finished', batch: null, error: null, check_only: true })
      return
    }
    const found = new Map<string, TrackItem>()
    const started = progress.started ?? ''
    progress.searched = pending.length
    for (const [index, pass] of progress.passes.entries()) {
      const todo = pending.filter(
        (t) => !found.has(t.key) && (pass.mode !== 'mp3' || t.status !== 'mp3'),
      )
      if (stopRequested) break
      if (!todo.length || (pass.mode === 'mp3' && !settings.mp3_fallback)) {
        progress.passes[index] = { ...pass, status: 'skipped' }
        continue
      }
      progress.passes[index] = { ...pass, status: 'running', total: todo.length }
      say(`Pasada ${pass.label}: ${todo.length} tracks.`, { phase: 'searching' })
      for (const t of todo) {
        if (stopRequested) break
        say(`Buscando: ${t.display}`, { current: t.display, current_state: 'searching' })
        await sleep(tick * 2)
        const lucky =
          (t.position + index) % 3 === 0 || (pass.mode === 'mp3' && t.position % 2 === 0)
        const p = progress.passes[index]
        if (lucky) {
          say(`Descargando: ${t.display}`, { current_state: 'downloading' })
          await sleep(tick * 3)
          const status: TrackStatus =
            pass.mode === 'mp3'
              ? 'mp3'
              : index === 0
                ? 'extended'
                : index === 1
                  ? 'longer'
                  : 'original'
          const mix = mixFor(status, t.remix, t.spotify_version)
          const ext = status === 'mp3' ? 'mp3' : 'wav'
          const name = `${t.artists} - ${t.title} (${mix}).${ext}`
          const updated: TrackItem = {
            ...t,
            status,
            mix,
            fresh: true,
            failures: [],
            download: {
              path: `${settings.music_dir}\\${name}`,
              name,
              mix,
              quality: QUALITY[status],
              duration: t.duration + (index < 2 ? 70 : 0),
              size: t.duration * 200_000,
              date: started,
              source_name: name,
              in_music_dir: true,
            },
          }
          found.set(t.key, updated)
          tracks = tracks.map((x) => (x.key === t.key ? updated : x))
          progress.passes[index] = { ...p, done: p.done + 1, found: p.found + 1 }
          say(`Conseguido: ${name}`, { downloaded: found.size })
        } else {
          progress.passes[index] = { ...p, done: p.done + 1 }
          say(`Sin resultado: ${t.display}`)
        }
      }
      const p = progress.passes[index]
      progress.passes[index] = { ...p, status: 'done' }
    }
    const status = stopRequested ? 'stopped' : 'done'
    progress.passes = progress.passes.map((p) =>
      p.status === 'pending'
        ? { ...p, status: 'skipped' }
        : p.status === 'running'
          ? { ...p, status: 'done' }
          : p,
    )
    lastBatch = {
      started,
      finished: '2026-12-05 12:00',
      status,
      searched: pending.length,
      downloaded: [...found.values()].map((t) => ({
        key: t.key,
        name: t.download?.name.replace(/\.\w+$/, '') ?? t.display,
        category: t.status === 'mp3' ? 'original' : (t.status as BatchItem['category']),
        is_mp3: t.status === 'mp3',
        quality: t.download?.quality ?? '',
        replaced_mp3: false,
        reason: '',
        attempts: [],
      })),
      missing: pending
        .filter((t) => !found.has(t.key))
        .map((t) => ({
          key: t.key,
          name: t.display,
          category: null,
          is_mp3: false,
          quality: '',
          replaced_mp3: t.status === 'mp3',
          reason:
            t.status === 'mp3'
              ? 'No hay WAV; sigues teniendo el MP3.'
              : stopRequested
                ? 'No se llegó a buscar.'
                : 'Sin resultados.',
          attempts: [],
        })),
    }
    say(
      `Descarga ${status === 'done' ? 'terminada' : 'parada'}: ${found.size} descargados, ${pending.length - found.size} sin conseguir.`,
      { running: false, phase: 'idle', current: null, current_state: null },
    )
    emitBridgeEvent({
      type: 'sync_finished',
      batch: structuredClone(lastBatch),
      error: null,
      check_only: false,
    })
  }

  return {
    async get_overview() {
      return ok(overview())
    },
    async import_playlist(path) {
      if (progress.running)
        return fail('Espera a que termine la descarga para cambiar de playlist.')
      // En el navegador no hay diálogo: siempre se importa la playlist de ejemplo.
      void path
      emitBridgeEvent({ type: 'importing', name: 'Tech House' })
      await sleep(tick * 6)
      playlist = { name: 'Tech House', imported_at: '2026-12-05 11:30', tracks: SAMPLE.length }
      tracks = buildTracks(settings.music_dir || musicDir).map((t) =>
        t.status === 'owned'
          ? t
          : { ...t, status: 'missing', download: null, fresh: false, failures: [] },
      )
      return ok(playlist)
    },
    async set_decision(key, path, decision) {
      tracks = tracks.map((t) => {
        if (t.key !== key) return t
        if (decision === 'different')
          return { ...t, copies: t.copies.filter((c) => c.path !== path) }
        const copies = t.copies.map((c) =>
          c.path === path
            ? { ...c, level: decision === 'same' ? ('confirmed' as const) : ('possible' as const) }
            : c,
        )
        const owned = copies.some((c) => c.level !== 'possible')
        return { ...t, copies, status: t.download ? t.status : owned ? 'owned' : 'missing' }
      })
      return ok(null)
    },
    async audio_url(path) {
      if (path.toLowerCase().endsWith('.aiff'))
        return fail('Los .aiff no se pueden escuchar dentro de la app.')
      return ok(toneUrl(path.length))
    },
    async reveal() {
      return ok(null)
    },
    async recycle(path) {
      tracks = tracks.map((t) => ({
        ...t,
        copies: t.copies.filter((c) => c.path !== path),
        ...(t.download?.path === path ? { download: null, status: 'missing' as const } : {}),
      }))
      return ok(null)
    },
    async open_music_dir() {
      return settings.music_dir ? ok(null) : fail('Primero elige tu carpeta de música.')
    },
    async open_in_spotify() {
      return ok(null)
    },
    async start_sync(opts) {
      if (progress.running) return fail('Ya hay una descarga en marcha.')
      if (!settings.music_dir) return fail('Primero elige tu carpeta de música en Ajustes.')
      if (!playlist) return fail('Primero importa tu playlist (la exportación de Exportify).')
      if (!opts.check_only && !(settings.soulseek_user && hasPassword))
        return fail('Falta tu cuenta de Soulseek: ponla en Ajustes.')
      stopRequested = false
      log = []
      progress = {
        ...idle(),
        running: true,
        phase: 'preparing',
        check_only: Boolean(opts.check_only),
        started: '2026-12-05 11:58',
        passes: PASSES.map((p) => ({ ...p, status: 'pending', total: 0, done: 0, found: 0 })),
      }
      void runSync(opts)
      return ok({ progress: structuredClone(progress), log: [] })
    },
    async stop_sync() {
      stopRequested = true
      return ok(null)
    },
    async sync_status() {
      return ok({ progress: structuredClone(progress), log: [...log] })
    },
    async last_batch() {
      return ok(structuredClone(lastBatch))
    },
    async get_settings() {
      return ok(view())
    },
    async update_settings(changes) {
      if (
        changes.concurrent_downloads !== undefined &&
        (changes.concurrent_downloads < 1 || changes.concurrent_downloads > 8)
      )
        return fail('Valor no válido en: concurrent_downloads')
      settings = { ...settings, ...changes }
      return ok(view())
    },
    async choose_music_dir() {
      settings = { ...settings, music_dir: musicDir }
      return ok(view())
    },
    async set_account(user, password) {
      settings = { ...settings, soulseek_user: user.trim() }
      if (password !== null) hasPassword = password !== ''
      return ok(view())
    },
    async open_external() {
      return ok(null)
    },
    async open_data_dir() {
      return ok(null)
    },
    async app_info() {
      return ok({
        version: '1.0.0',
        data_dir: 'C:\\Users\\dj\\AppData\\Local\\Crate',
        tools: { sockseek: true, ffmpeg: true, ffprobe: true },
      })
    },
  }
}
