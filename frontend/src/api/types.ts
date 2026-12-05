// Tipos de lo que devuelve el motor de Python (backend/src/crate).

/** Cómo está cada track de la playlist. */
export type TrackStatus = 'extended' | 'longer' | 'original' | 'mp3' | 'owned' | 'missing'

export type MatchLevel = 'confirmed' | 'sure' | 'possible'

export interface FileCopy {
  path: string
  name: string
  relative: string
  ext: string
  duration: number
  kbps: number
  size: number
  level: MatchLevel
}

export interface DownloadInfo {
  path: string
  name: string
  mix: string
  quality: string
  duration: number | null
  size: number
  date: string
  source_name: string
  in_music_dir: boolean
}

export interface TrackItem {
  key: string
  spotify_uri: string
  display: string
  artist: string
  artists: string
  title: string
  remix: string
  spotify_version: string
  album: string
  label: string
  year: string
  added: string
  bpm: number | null
  duration: number
  position: number
  status: TrackStatus
  mix: string
  download: DownloadInfo | null
  copies: FileCopy[]
  failures: string[]
  fresh: boolean
}

export interface PlaylistInfo {
  name: string
  imported_at: string
  tracks: number
}

export interface Overview {
  playlist: PlaylistInfo | null
  music_dir: string
  music_dir_exists: boolean
  tracks: TrackItem[]
  counts: Record<TrackStatus, number>
  total: number
  bytes: number
}

export interface SettingsValues {
  music_dir: string
  soulseek_user: string
  mp3_fallback: boolean
  retry_mp3_as_wav: boolean
  concurrent_downloads: number
  queue_wait_s: number
  short_margin_s: number
  longer_extra_s: number
  longer_window_s: number
}

export interface SettingsView {
  values: SettingsValues
  has_password: boolean
  music_dir_exists: boolean
  defaults: SettingsValues
}

export type PassMode = 'by_name' | 'by_length' | 'original' | 'mp3'
export type PassStatus = 'pending' | 'running' | 'done' | 'skipped'

export interface PassState {
  mode: PassMode
  label: string
  detail: string
  status: PassStatus
  total: number
  done: number
  found: number
}

export interface Progress {
  running: boolean
  phase: 'preparing' | 'scanning' | 'searching' | 'finishing' | 'idle'
  message: string
  check_only: boolean
  started: string | null
  searched: number
  downloaded: number
  current: string | null
  current_state: 'searching' | 'downloading' | null
  passes: PassState[]
}

export interface SyncStatus {
  progress: Progress
  log: string[]
}

export interface SyncOptions {
  limit?: number | null
  from_end?: boolean
  check_only?: boolean
}

export interface BatchItem {
  key: string
  name: string
  category: 'extended' | 'longer' | 'original' | null
  is_mp3: boolean
  quality: string
  replaced_mp3: boolean
  reason: string
  attempts: string[]
}

export interface Batch {
  started: string
  finished: string | null
  status: 'running' | 'done' | 'stopped'
  searched: number
  downloaded: BatchItem[]
  missing: BatchItem[]
}

export interface AppInfo {
  version: string
  data_dir: string
  tools: Record<'sockseek' | 'ffmpeg' | 'ffprobe', boolean>
}

export type BridgeEvent =
  | { type: 'sync'; progress: Progress; lines: string[] }
  | { type: 'sync_finished'; batch: Batch | null; error: string | null; check_only: boolean }
  | { type: 'importing'; name: string }
  | { type: 'playlist_imported'; playlist: PlaylistInfo }
  | { type: 'error'; error: string }
