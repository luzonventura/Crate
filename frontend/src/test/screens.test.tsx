import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it } from 'vitest'

import App from '../App'
import { setRawApi } from '../api/bridge'
import { createMockApi, type MockOptions } from '../api/mock'

function start(options: MockOptions = {}) {
  setRawApi(createMockApi({ tick: 1, ...options }))
  return { user: userEvent.setup(), ...render(<App />) }
}

afterEach(() => setRawApi(null))

describe('Biblioteca', () => {
  it('muestra cuánto tienes y qué falta', async () => {
    start()
    expect(await screen.findByRole('heading', { name: /30\s*\/\s*36/ })).toBeInTheDocument()
    expect(screen.getByText('Faltan 6.')).toBeInTheDocument()
    expect(screen.getByText('Where You Are')).toBeInTheDocument()
  })

  it('filtra por estado y busca sin tildes', async () => {
    const { user } = start()
    await screen.findByText('Where You Are')
    await user.click(screen.getByRole('button', { name: 'Faltan' }))
    expect(screen.queryByText('Where You Are')).not.toBeInTheDocument()
    expect(screen.getByText('Brasuca Vibes')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Todos' }))
    await user.type(screen.getByPlaceholderText(/Buscar artista/), 'malone')
    await waitFor(() => expect(screen.queryByText('Where You Are')).not.toBeInTheDocument())
    expect(screen.getByText('Malóne')).toBeInTheDocument()
  })

  it('abre los detalles y confirma una posible copia', async () => {
    const { user } = start()
    await screen.findByText('Where You Are')
    await user.click(screen.getByRole('button', { name: 'Revisar' }))
    const row = screen.getByText('Drugs From Amsterdam').closest('li') as HTMLElement
    await user.click(within(row).getByRole('button', { name: 'Ver detalles' }))
    expect(within(row).getByText('¿Es la misma?')).toBeInTheDocument()
    await user.click(within(row).getByRole('button', { name: /Sí/ }))
    expect(await screen.findByText(/no se buscará/)).toBeInTheDocument()
  })

  it('pide confirmación antes de enviar a la Papelera', async () => {
    const { user } = start()
    await screen.findByText('Where You Are')
    const row = screen.getByText('Where You Are').closest('li') as HTMLElement
    await user.click(within(row).getByRole('button', { name: 'Ver detalles' }))
    await user.click(within(row).getByRole('button', { name: /A la Papelera/ }))
    const dialog = await screen.findByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: 'Cancelar' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    // Cancelar no toca nada: el archivo sigue ahí.
    expect(within(row).getByText(/Where You Are \(Extended Mix\)\.wav$/)).toBeInTheDocument()
  })
})

describe('Primeros pasos', () => {
  it('lleva de cero a la biblioteca', async () => {
    const { user } = start({ fresh: true })
    expect(await screen.findByText('Monta tu caja')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Elegir carpeta' }))
    await user.click(await screen.findByRole('button', { name: 'Elegir archivo .csv' }))
    // Mientras se importa sale el «Importando playlist», y se va al terminar.
    expect(await screen.findByText('Importando playlist')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByText('Importando playlist')).toBeNull(), {
      timeout: 3000,
    })
    expect(
      await screen.findByText(/Playlist «Tech House» importada: 36 tracks/),
    ).toBeInTheDocument()
    await user.type(await screen.findByLabelText('Usuario'), 'dj')
    await user.type(screen.getByLabelText(/Contraseña/), 'secreto')
    // Con carpeta y playlist ya se puede ver la biblioteca sin la cuenta.
    expect(screen.getByRole('button', { name: 'Ver mi biblioteca' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Guardar cuenta' }))
    // Con los tres pasos hechos, la biblioteca aparece sola.
    expect(await screen.findByText(/tracks en tu carpeta/)).toBeInTheDocument()
  })
})

describe('Descargar', () => {
  it('lanza una descarga, la sigue en directo y enseña el resumen', async () => {
    window.location.hash = '#/sync'
    const { user } = start({ tick: 2 })
    await user.click(await screen.findByRole('button', { name: 'Empezar a descargar' }))
    expect(await screen.findByRole('button', { name: 'Parar' })).toBeInTheDocument()
    expect(
      await screen.findByRole('heading', { name: /Última descarga/ }, { timeout: 8000 }),
    ).toBeInTheDocument()
    expect(screen.getByText(/^Descarga terminada: \d+ tracks? nuevos?\.$/)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: /Descargados/ })).toBeInTheDocument()
  }, 12_000)

  it('sin cuenta no deja descargar, pero sí revisar', async () => {
    window.location.hash = '#/sync'
    const api = createMockApi({ tick: 1 })
    await api.set_account('', '')
    setRawApi(api)
    const user = userEvent.setup()
    render(<App />)
    expect(await screen.findByText(/falta tu cuenta de Soulseek/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Empezar a descargar' })).toBeDisabled()
    await user.click(screen.getByLabelText(/Solo revisar/))
    await user.click(screen.getByRole('button', { name: 'Revisar mi carpeta' }))
    expect(await screen.findByText(/biblioteca está al día/)).toBeInTheDocument()
  })
})

describe('Ajustes', () => {
  it('cambia un interruptor y nunca enseña la contraseña', async () => {
    window.location.hash = '#/settings'
    const { user } = start()
    const toggle = await screen.findByRole('switch', { name: /bajar el MP3/ })
    expect(toggle).toHaveAttribute('aria-checked', 'true')
    await user.click(toggle)
    await waitFor(() => expect(toggle).toHaveAttribute('aria-checked', 'false'))
    expect(screen.getByLabelText(/Contraseña/)).toHaveValue('')
    expect(screen.getByText('· guardada')).toBeInTheDocument()
  })
})
