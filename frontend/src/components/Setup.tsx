// Primeros pasos: lo mínimo para empezar, en tres pasos y en este orden.

import { useState, type ReactNode } from 'react'

import { api, errorText } from '../api/bridge'
import type { Overview, SettingsView } from '../api/types'
import { date, shortPath } from '../lib/format'
import { useApp } from '../state/context'
import { AccountForm } from './AccountForm'
import { CheckIcon, ExternalLink } from './ui'

const EXPORTIFY = 'https://watsonbox.github.io/exportify/'

function Step({
  n,
  title,
  done,
  summary,
  children,
}: {
  n: number
  title: string
  done: boolean
  summary?: ReactNode
  children: ReactNode
}) {
  return (
    <li
      className="grid animate-rise gap-x-10 gap-y-5 border-t border-line py-9 lg:grid-cols-[18rem_1fr]"
      style={{ animationDelay: `${n * 80}ms` }}
    >
      <div className="flex items-start gap-4">
        <span
          className={`flex size-9 shrink-0 items-center justify-center rounded-full border font-mono text-sm ${
            done ? 'border-signal bg-signal text-ink' : 'border-line-strong text-fog'
          }`}
        >
          {done ? <CheckIcon /> : n}
        </span>
        <div>
          <h2 className="display text-3xl">{title}</h2>
          {done && summary && <p className="voice mt-1 text-lg text-fog">{summary}</p>}
        </div>
      </div>
      <div className="space-y-4 text-sm leading-relaxed text-fog">{children}</div>
    </li>
  )
}

export function Setup({
  overview,
  view,
  onDone,
}: {
  overview: Overview
  view: SettingsView
  onDone(): void
}) {
  const { setSettings, reload, notify, importPlaylist } = useApp()
  const [busy, setBusy] = useState(false)

  const chooseFolder = async () => {
    try {
      const next = await api.chooseMusicDir()
      if (next) {
        setSettings(next)
        await reload()
      }
    } catch (err) {
      notify(errorText(err), 'error')
    }
  }

  const importCsv = async () => {
    setBusy(true)
    await importPlaylist()
    setBusy(false)
  }

  const hasFolder = Boolean(view.values.music_dir) && view.music_dir_exists
  const hasPlaylist = overview.playlist !== null
  const hasAccount = Boolean(view.values.soulseek_user) && view.has_password

  return (
    <div className="pb-16">
      <header className="booth-glow -mx-5 -mt-10 px-5 pt-14 pb-14 sm:-mx-10 sm:-mt-12 sm:px-10">
        <p className="label animate-rise">Primeros pasos</p>
        <h1 className="mt-5">
          <span className="line-mask">
            <span className="display text-[clamp(4rem,9vw,9rem)]">Monta tu caja</span>
          </span>
        </h1>
        <p className="voice mt-4 max-w-2xl animate-rise text-2xl leading-snug text-fog [animation-delay:120ms]">
          Crate compara tu playlist de Spotify con tu carpeta de música y descarga lo que te falta,
          en la mejor versión que encuentre.
        </p>
      </header>

      <ol>
        <Step
          n={1}
          title="Tu carpeta de música"
          done={hasFolder}
          summary={shortPath(view.values.music_dir, 3)}
        >
          <p className="max-w-xl">
            Donde guardas tus tracks. Crate mira lo que ya tienes para no descargarlo dos veces y
            deja ahí lo nuevo.
          </p>
          <button
            type="button"
            className={hasFolder ? 'btn-ghost' : 'btn-primary'}
            onClick={chooseFolder}
          >
            {hasFolder ? 'Cambiar carpeta' : 'Elegir carpeta'}
          </button>
        </Step>

        <Step
          n={2}
          title="Tu playlist"
          done={hasPlaylist}
          summary={
            overview.playlist &&
            `${overview.playlist.name} · ${overview.playlist.tracks} tracks · ${date(overview.playlist.imported_at)}`
          }
        >
          <p className="max-w-xl">
            Abre{' '}
            <ExternalLink url={EXPORTIFY} className="link text-chalk">
              Exportify
            </ExternalLink>
            , entra con tu cuenta de Spotify y exporta la playlist. Luego elige el archivo .csv que
            te descarga, o suéltalo encima de esta ventana.
          </p>
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              className={hasPlaylist ? 'btn-ghost' : 'btn-primary'}
              disabled={busy}
              onClick={importCsv}
            >
              {hasPlaylist ? 'Importar otra' : 'Elegir archivo .csv'}
            </button>
            <ExternalLink url={EXPORTIFY} className="btn-ghost">
              Abrir Exportify
            </ExternalLink>
          </div>
        </Step>

        <Step
          n={3}
          title="Tu cuenta de Soulseek"
          done={hasAccount}
          summary={view.values.soulseek_user}
        >
          <p className="max-w-xl">
            Hace falta para descargar. Si todavía no tienes, inventa un usuario y una contraseña:
            Soulseek crea la cuenta la primera vez que entras. La contraseña se guarda en el
            Administrador de credenciales de Windows, no en un archivo.
          </p>
          <AccountForm view={view} compact />
        </Step>
      </ol>

      {hasFolder && hasPlaylist && (
        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-line pt-8">
          <p className="voice text-2xl text-fog">
            Ya puedes ver tu biblioteca; la cuenta, cuando quieras.
          </p>
          <button type="button" className="btn-signal" onClick={onDone}>
            Ver mi biblioteca
          </button>
        </div>
      )}
    </div>
  )
}
