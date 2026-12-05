// Ajustes: lo importante arriba y a la vista; lo fino, plegado en «Avanzado».

import { useEffect, useId, useState, type ReactNode } from 'react'

import { api, errorText } from '../api/bridge'
import type { AppInfo, SettingsValues, SettingsView } from '../api/types'
import { AccountForm } from '../components/AccountForm'
import { ExternalLink, FolderIcon, Spinner } from '../components/ui'
import { date, duration } from '../lib/format'
import { useApp } from '../state/context'

const EXPORTIFY = 'https://watsonbox.github.io/exportify/'

function Section({
  title,
  hint,
  children,
}: {
  title: string
  hint?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="grid animate-rise gap-x-12 gap-y-6 border-t border-line py-9 lg:grid-cols-[20rem_1fr]">
      <div>
        <h2 className="display text-4xl">{title}</h2>
        {hint && <p className="mt-3 max-w-sm text-sm leading-relaxed text-fog">{hint}</p>}
      </div>
      <div className="min-w-0 space-y-5">{children}</div>
    </section>
  )
}

function Toggle({
  label,
  hint,
  checked,
  onChange,
}: {
  label: string
  hint: string
  checked: boolean
  onChange(value: boolean): void
}) {
  const id = useId()
  return (
    <div className="flex items-start justify-between gap-6 border-b border-line pb-5 last:border-0">
      <label htmlFor={id} className="cursor-pointer">
        <span className="text-chalk">{label}</span>
        <span className="mt-1 block max-w-lg text-sm leading-relaxed text-fog">{hint}</span>
      </label>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={`relative mt-0.5 h-6 w-11 shrink-0 rounded-full border transition-colors duration-300 ${
          checked ? 'border-signal bg-signal-deep' : 'border-line-strong bg-ink'
        }`}
      >
        <span
          aria-hidden
          className={`absolute top-0.5 left-0.5 size-[18px] rounded-full transition-transform duration-300 ease-[var(--ease-out-expo)] ${
            checked ? 'translate-x-5 bg-chalk' : 'bg-fog'
          }`}
        />
      </button>
    </div>
  )
}

type NumberKey =
  'concurrent_downloads' | 'queue_wait_s' | 'longer_extra_s' | 'short_margin_s' | 'longer_window_s'

const ADVANCED: {
  key: NumberKey
  label: string
  hint: string
  min: number
  max: number
  unit: string
}[] = [
  {
    key: 'concurrent_downloads',
    label: 'Descargas a la vez',
    hint: 'Más va más rápido, pero algunas fuentes cortan si les pides mucho.',
    min: 1,
    max: 8,
    unit: '',
  },
  {
    key: 'queue_wait_s',
    label: 'Espera en cola',
    hint: 'Cuánto esperar a quien tiene el archivo antes de probar con otro.',
    min: 30,
    max: 1800,
    unit: 's',
  },
  {
    key: 'longer_extra_s',
    label: '«Más larga» es al menos',
    hint: 'Cuántos segundos más que en Spotify tiene que durar para contar como versión larga.',
    min: 5,
    max: 180,
    unit: 's',
  },
  {
    key: 'longer_window_s',
    label: 'Amplitud de la búsqueda',
    hint: 'Hasta dónde se aceptan versiones largas: hasta el mínimo más dos veces esto. Más allá suele ser un set o un mix entero.',
    min: 30,
    max: 600,
    unit: 's',
  },
  {
    key: 'short_margin_s',
    label: 'Margen por debajo',
    hint: 'Un archivo puede durar hasta esto menos que en Spotify (si no, está cortado).',
    min: 0,
    max: 120,
    unit: 's',
  },
]

function Advanced({ view }: { view: SettingsView }) {
  const { setSettings, notify } = useApp()
  const [draft, setDraft] = useState<Pick<SettingsValues, NumberKey>>(view.values)
  const changes = Object.fromEntries(
    ADVANCED.filter(({ key }) => draft[key] !== view.values[key]).map(({ key }) => [
      key,
      draft[key],
    ]),
  ) as Partial<SettingsValues>
  const dirty = Object.keys(changes).length > 0
  const isDefault = ADVANCED.every(({ key }) => view.values[key] === view.defaults[key])

  const save = async (next: Partial<SettingsValues>) => {
    try {
      const saved = await api.updateSettings(next)
      setSettings(saved)
      setDraft(saved.values)
      notify('Ajustes guardados.', 'ok')
    } catch (err) {
      notify(errorText(err), 'error')
    }
  }

  return (
    <details className="group border border-line">
      <summary className="flex cursor-pointer list-none items-center justify-between px-5 py-4">
        <span>
          <span className="text-chalk">Avanzado</span>
          <span className="ml-3 text-sm text-fog">
            {isDefault ? 'Valores recomendados' : 'Personalizado'}
          </span>
        </span>
        <span className="label transition-transform group-open:rotate-180">▾</span>
      </summary>
      <div className="space-y-6 border-t border-line px-5 py-6">
        {ADVANCED.map(({ key, label, hint, min, max, unit }) => (
          <div key={key} className="grid gap-x-6 gap-y-2 sm:grid-cols-[1fr_8rem] sm:items-center">
            <label htmlFor={`adv-${key}`}>
              <span className="text-sm text-chalk">{label}</span>
              <span className="mt-0.5 block text-xs leading-relaxed text-fog">{hint}</span>
            </label>
            <div className="flex items-center gap-2">
              <input
                id={`adv-${key}`}
                type="number"
                min={min}
                max={max}
                className="field timecode py-2 text-right"
                value={Number.isNaN(draft[key]) ? '' : draft[key]}
                onChange={(e) => setDraft({ ...draft, [key]: e.target.valueAsNumber })}
              />
              <span className="label w-3">{unit}</span>
            </div>
          </div>
        ))}
        <div className="flex flex-wrap gap-3 pt-2">
          <button
            type="button"
            className="btn-primary"
            disabled={!dirty}
            onClick={() => save(changes)}
          >
            Guardar
          </button>
          <button
            type="button"
            className="btn-ghost"
            disabled={isDefault}
            onClick={() =>
              save(Object.fromEntries(ADVANCED.map(({ key }) => [key, view.defaults[key]])))
            }
          >
            Volver a los recomendados
          </button>
        </div>
        <p className="text-xs text-fog">
          Con los valores actuales, una versión «más larga» dura entre{' '}
          {duration(view.values.longer_extra_s)} y{' '}
          {duration(view.values.longer_extra_s + 2 * view.values.longer_window_s)} más que la de
          Spotify.
        </p>
      </div>
    </details>
  )
}

export function Settings() {
  const { settings, setSettings, overview, reload, notify, importPlaylist } = useApp()
  const [info, setInfo] = useState<AppInfo | null>(null)
  useEffect(() => {
    api.appInfo().then(setInfo, () => {})
  }, [])

  if (!settings) return <Spinner label="Cargando ajustes" />
  const v = settings.values

  const update = async (changes: Partial<SettingsValues>) => {
    try {
      setSettings(await api.updateSettings(changes))
    } catch (err) {
      notify(errorText(err), 'error')
    }
  }

  const chooseFolder = async () => {
    try {
      const next = await api.chooseMusicDir()
      if (next) {
        setSettings(next)
        await reload()
        notify('Carpeta de música cambiada.', 'ok')
      }
    } catch (err) {
      notify(errorText(err), 'error')
    }
  }

  const playlist = overview?.playlist
  const missingTools = info ? Object.entries(info.tools).filter(([, found]) => !found) : []

  return (
    <div className="pb-16">
      <header className="pb-12">
        <p className="label animate-rise">Configuración</p>
        <h1 className="mt-5">
          <span className="line-mask">
            <span className="display text-[clamp(4rem,9vw,9rem)]">Ajustes</span>
          </span>
        </h1>
      </header>

      <Section
        title="Tu música"
        hint="Donde guardas tus tracks. Crate no descarga lo que ya está aquí, y deja aquí lo nuevo."
      >
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3 border border-line bg-booth px-4 py-3.5">
          <FolderIcon className="shrink-0 text-signal" />
          <p className="min-w-0 flex-1 font-mono text-sm break-all">
            {v.music_dir || <span className="text-fog">Sin elegir</span>}
          </p>
          {v.music_dir && !settings.music_dir_exists && (
            <span className="label !text-bad">No se encuentra</span>
          )}
        </div>
        <div className="flex flex-wrap gap-3">
          <button type="button" className="btn-ghost" onClick={chooseFolder}>
            {v.music_dir ? 'Cambiar carpeta' : 'Elegir carpeta'}
          </button>
          {settings.music_dir_exists && (
            <button
              type="button"
              className="btn-ghost"
              onClick={() => api.openMusicDir().catch((e) => notify(errorText(e), 'error'))}
            >
              Abrir
            </button>
          )}
        </div>
      </Section>

      <Section
        title="Playlist"
        hint={
          <>
            Exporta tu playlist de Spotify con{' '}
            <ExternalLink url={EXPORTIFY} className="link text-chalk">
              Exportify
            </ExternalLink>{' '}
            e importa el .csv. Cuando añadas tracks en Spotify, vuelve a exportarla e importarla: lo
            ya descargado se conserva.
          </>
        }
      >
        {playlist ? (
          <p>
            <span className="display text-3xl">{playlist.name}</span>
            <span className="voice ml-3 text-xl text-fog">
              {playlist.tracks} tracks · importada el {date(playlist.imported_at)}
            </span>
          </p>
        ) : (
          <p className="text-fog">Todavía no has importado ninguna.</p>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <button type="button" className="btn-ghost" onClick={() => void importPlaylist()}>
            {playlist ? 'Importar una nueva' : 'Importar .csv'}
          </button>
          <span className="text-xs text-fog">o suelta el archivo encima de la ventana</span>
        </div>
      </Section>

      <Section
        title="Soulseek"
        hint="Tu cuenta para descargar. La contraseña se guarda en el Administrador de credenciales de Windows; la app nunca la muestra."
      >
        <AccountForm key={`${v.soulseek_user}-${settings.has_password}`} view={settings} />
      </Section>

      <Section
        title="Formato"
        hint="Todo se guarda en WAV: FLAC y AIFF se convierten sin perder calidad."
      >
        <Toggle
          label="Si no existe en WAV, bajar el MP3 de 320 kbps"
          hint="Para los tracks que nadie comparte sin pérdida. Así no te quedas sin ellos."
          checked={v.mp3_fallback}
          onChange={(value) => void update({ mp3_fallback: value })}
        />
        <Toggle
          label="Volver a buscar en WAV lo que tienes en MP3"
          hint="Cada vez que descargas. Si aparece, el MP3 va a la Papelera y te quedas con el WAV."
          checked={v.retry_mp3_as_wav}
          onChange={(value) => void update({ retry_mp3_as_wav: value })}
        />
        <Advanced key={JSON.stringify(settings.values)} view={settings} />
      </Section>

      <Section title="Crate" hint="Versión, datos de la app y herramientas que usa.">
        {info && (
          <dl className="grid max-w-xl grid-cols-[8rem_1fr] gap-y-2 text-sm">
            <dt className="text-fog">Versión</dt>
            <dd className="timecode">{info.version}</dd>
            <dt className="text-fog">Datos</dt>
            <dd className="min-w-0">
              <button
                type="button"
                className="link text-left font-mono text-xs break-all"
                onClick={() => void api.openDataDir()}
              >
                {info.data_dir}
              </button>
            </dd>
            <dt className="text-fog">Herramientas</dt>
            <dd>
              {missingTools.length === 0 ? (
                <span className="text-ok">Todo listo para descargar</span>
              ) : (
                <span className="text-bad">
                  Falta {missingTools.map(([name]) => name).join(', ')}
                </span>
              )}
            </dd>
          </dl>
        )}
      </Section>
    </div>
  )
}
