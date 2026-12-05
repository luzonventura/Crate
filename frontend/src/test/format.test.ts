import { describe, expect, it } from 'vitest'

import { date, duration, fold, plural, shortPath, size } from '../lib/format'
import { href, parseRoute } from '../lib/router'

describe('format', () => {
  it('duraciones', () => {
    expect(duration(245)).toBe('4:05')
    expect(duration(59.6)).toBe('1:00')
    expect(duration(null)).toBe('–:––')
    expect(duration(Number.NaN)).toBe('–:––')
  })

  it('tamaños', () => {
    expect(size(0)).toBe('0 MB')
    expect(size(5 * 1024 ** 2)).toBe('5 MB')
    expect(size(1.5 * 1024 ** 3)).toBe('1,5 GB')
  })

  it('fechas', () => {
    expect(date('2026-12-03 01:12')).toBe('3 dic 2026, 01:12')
    expect(date('2025-02-14')).toBe('14 feb 2025')
    expect(date('')).toBe('')
    expect(date('raro')).toBe('raro')
  })

  it('plurales, rutas cortas y búsqueda sin tildes', () => {
    expect(plural(1, 'track', 'tracks')).toBe('1 track')
    expect(plural(1200, 'track', 'tracks')).toBe(
      '1200 tracks'.replace('1200', (1200).toLocaleString('es-ES')),
    )
    expect(shortPath('C:\\Users\\dj\\Music\\Tech-House')).toBe('…\\Music\\Tech-House')
    expect(shortPath('D:\\Music')).toBe('D:\\Music')
    expect(fold('Malóne – ÑU')).toBe('malone – nu')
  })
})

describe('router', () => {
  it('ida y vuelta', () => {
    for (const name of ['library', 'sync', 'settings'] as const) {
      expect(parseRoute(href({ name }))).toEqual({ name })
    }
    expect(parseRoute('#/lo-que-sea')).toEqual({ name: 'library' })
  })
})
